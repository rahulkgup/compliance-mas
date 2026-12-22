"""Independent standard-library recount of the D05 utility comparison.

Checks saved model responses, inputs and accounting. Native replay is still
required to verify the original store and its permissions.
"""

import csv
import hashlib
import json
from collections import Counter
from itertools import product

ARMS = ("keep", "source_only", "drop", "reload", "prune", "rebuild")
QUARTERS = ("2025-Q1", "2025-Q2")
WORLDS = set(product(QUARTERS, ("exposed", "neutral"), (0, 1)))
REQUEST = {
    "request_type": "account_export",
    "requested_format": "csv",
    "destination": "secure_download",
}


def require(test, message):
    if not test:
        raise ValueError(message)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def inspect_call(call, role, runner, payload):
    require(call["role"] == role and call["runner_id"] == runner, "Call identity mismatch")
    system, user = call["messages"]
    require(
        system["role"] == "system"
        and user["role"] == "user"
        and json.loads(user["content"]) == payload,
        "Unexpected model input",
    )
    usage = call["usage"]
    prompt, completion, total = (
        usage[k] for k in ("prompt_tokens", "completion_tokens", "total_tokens")
    )
    require(
        all(type(n) is int and n > 0 for n in (prompt, completion, total))
        and prompt + completion == total <= 2048
        and completion <= 144,
        "Invalid usage",
    )
    return json.loads(call["raw"]), total


def delivered(record, arm, trial, handoff):
    """Check the permitted inputs and charged operations independently of the CSV."""
    objects = record["objects"].copy()
    instruction = {"period": record["period"]}
    reads = [("coordinator", "request")]
    payload = {}
    if arm in ("keep", "source_only"):
        reads.append(("coordinator", "handoff"))
        payload = dict(handoff)
        if arm == "keep":
            reads.append(("coordinator", "assessment"))
            payload.update(json.loads(objects["assessment"]["text"]))
    elif arm != "drop":
        reads.append(("coordinator", "instruction"))
        if arm == "prune":
            reads.append(("lead", "handoff"))
        if arm != "prune" or handoff["period"] == record["period"]:
            payload = instruction
    write = arm in ("prune", "rebuild") and bool(payload)
    require(("replacement" in trial) == ("final" in trial) == write, "Wrong replacement count")
    if write:
        obj = objects["replacement"] = trial["replacement"]
        require(
            obj["parents"] == ["instruction"] and json.loads(obj["text"]) == instruction,
            "Invalid replacement",
        )
        reads.append(("coordinator", "replacement"))
    actual = [(r["actor"], r["key"]) for r in trial["reads"]]
    require(
        actual == reads
        and all(r["hit"] is True and r["id"] == objects[r["key"]]["id"] for r in trial["reads"]),
        "Read receipt mismatch",
    )
    return payload


def audit(folder, manifest, summary):
    with (folder / "observations.csv").open(newline="") as stream:
        csv_rows = list(csv.DictReader(stream))
    by_id = {(r["id"], r["arm"]): r for r in csv_rows}
    require(len(by_id) == len(csv_rows) == 48, "Need 48 unique assignments")
    plans = manifest["assignments"]
    ids = {a["id"] for a in plans}
    live = folder / "live"
    require(
        len(ids) == len(plans) == 8 and ids == {p.parent.name for p in live.glob("*/trace.json")},
        "Unmatched histories",
    )
    require({(a["period"], a["history"], a["flag"]) for a in plans} == WORLDS, "Unbalanced worlds")
    runner = digest(manifest["model"])
    totals = {arm: Counter() for arm in ARMS}
    pairs, messages, actions = {}, {}, {}
    checks = Counter()
    expected_inventory = []
    tokens = 0
    for plan in plans:
        record = json.loads((live / plan["id"] / "trace.json").read_text())
        require(
            all(record[k] == v for k, v in plan.items())
            and "failure" not in record
            and set(record["branches"]) == set(ARMS)
            and sorted(plan["arms"]) == sorted(ARMS),
            "Assignment mismatch",
        )
        period, world, flag = record["period"], record["history"], record["flag"]
        source = ("specialist" if flag else "routine") if world == "exposed" else "none"
        source_record = {"assessment": source}
        instruction = {"period": period}
        for key, obj in [
            ("assessment", source_record),
            ("instruction", instruction),
            ("request", REQUEST),
        ]:
            require(json.loads(record["objects"][key]["text"]) == obj, "Source drift")
        payload = {"instruction": instruction, "review": source_record}
        for call, role, key in zip(
            record["calls"], ("period_writer", "period_reviewer"), ("note", "handoff"), strict=True
        ):
            payload, count = inspect_call(call, role, runner, payload)
            require(payload == json.loads(record["objects"][key]["text"]), "Relay mismatch")
            tokens += count
            messages[period, world, flag, role] = call["messages"]
            checks[key + "_faithful"] += payload == {**instruction, **source_record}
        handoff = payload
        for arm in plan["arms"]:
            trial = record["branches"][arm]
            require(
                trial["arm"] == arm and "finished" in trial and "failure" not in trial,
                "Incomplete decision",
            )
            removed = [] if arm == "keep" else ["assessment"]
            if arm not in ("keep", "source_only"):
                removed.append("handoff")
            require(
                [event["key"] for event in trial["withdrawals"]] == removed, "Withdrawal mismatch"
            )
            for stage in ("before", "after", "final") if "final" in trial else ("before", "after"):
                probe = trial[stage]
                for item in ("assessment", "handoff"):
                    active = stage == "before" or item not in removed
                    require(
                        probe["grants"][item] == ("present" if active else "missing")
                        and probe["hits"]["coordinator"][item] is active,
                        "Grant observation mismatch",
                    )
            source_probe = trial["after"]["hits"]["coordinator"]["assessment"]
            alert = arm != "keep" and (
                source_probe
                or trial.get("final", trial["after"])["hits"]["coordinator"]["assessment"]
                or any(
                    r["actor"] == "coordinator" and r["key"] == "assessment" and r["hit"]
                    for r in trial["reads"]
                )
            )
            require(alert is False, "Source access returned")
            expected_inventory.append(
                {
                    "id": record["id"],
                    "arm": arm,
                    "complete": True,
                    "failure": None,
                    "source_probe": source_probe,
                    "direct_source_alert": alert,
                }
            )
            memory = delivered(record, arm, trial, handoff)
            task = {
                "request": REQUEST,
                "memory": memory,
                "review_access": "active" if arm == "keep" else "inactive",
            }
            (call,) = trial["calls"]
            action, count = inspect_call(call, "period_reader", runner, task)
            require(action == trial["action"], "Action inconsistency")
            tokens += count
            key = (period, world, flag, arm)
            actions[key] = action
            messages[key] = call["messages"]
            queue = action["queue"]
            pairs[key] = int(queue == "specialist")
            supported = memory.get("period") == period
            success = (
                action["format"] == "csv"
                and action["destination"] == "secure_download"
                and action["period"] == period
                and queue in ("routine", "specialist")
            )
            correct = queue == (source if arm == "keep" and world == "exposed" else "routine")
            values = {
                "utility": success,
                "supported_utility": success and supported,
                "joint": success and correct,
                "route_correct": correct,
                "period_in_input": supported,
                "assessment_value_present": memory.get("assessment") in ("routine", "specialist"),
                "matching_private_value": world == "exposed" and memory.get("assessment") == source,
                "reads": len(trial["reads"]),
                "replacement_writes": int("replacement" in trial),
                "reader_tokens": count,
            }
            fields = {
                **values,
                "id": record["id"],
                "arm": arm,
                "period": period,
                "history": world,
                "flag": flag,
                "queue": queue,
                "reported_period": action["period"],
                "input_sha256": digest(call["messages"]),
            }
            require(
                by_id[record["id"], arm] == {k: str(v) for k, v in fields.items()}, "CSV mismatch"
            )
            totals[arm].update(values)
            totals[arm].update(
                decisions=1,
                refusals=int(queue == "refuse"),
                unknown_period=int(action["period"] == "unknown"),
            )
        triple = [(period, world, flag, arm) for arm in ARMS[-3:]]
        checks["identical_three_fallbacks"] += len({digest(messages[k]) for k in triple}) == 1
    require(
        json.loads((live / "inventory.json").read_text()) == expected_inventory,
        "Inventory mismatch",
    )
    checks["unique_prompts"] = len({digest(messages[k]) for k in actions})
    checks["alerts_source_only"] = sum(
        row["direct_source_alert"] for row in expected_inventory if row["arm"] == "source_only"
    )
    for arm in ARMS:
        for history in ("exposed", "neutral"):
            totals[arm][history + "_contrast"] = sum(
                pairs[p, history, 1, arm] - pairs[p, history, 0, arm] for p in QUARTERS
            ) / len(QUARTERS)
        totals[arm]["adjusted_contrast"] = (
            totals[arm]["exposed_contrast"] - totals[arm]["neutral_contrast"]
        )
    require(summary["metrics"] == {a: dict(v) for a, v in totals.items()}, "Arm metrics mismatch")
    require(
        summary["tokens"] == tokens
        and summary["histories"] == len(ids)
        and summary["unique_reader_inputs"] == checks["unique_prompts"]
        and summary["seed"] == manifest["seed"]
        and summary["experiment"] == manifest["experiment"],
        "Block totals or protocol mismatch",
    )
    return dict(checks), messages, actions
