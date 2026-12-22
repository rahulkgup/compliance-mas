"""Replay D05 utility against fresh B-Flat stores before scoring, without inference."""

import argparse
import csv
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from .agents import PERIODS, QUEUES
from .bflat import DIGEST, artifact
from .natural_verify import Recorded, compare_snapshots
from .provenance import check_calls
from .run import CASE, check, request_data
from .utility import ARMS, PROTOCOL, WORLDS, calls_for, inventory, run_history, schedule


def normalized(data):
    """Native replay has new wall-clock times. All other evidence must match."""
    if isinstance(data, dict):
        return {
            k: normalized(v)
            for k, v in data.items()
            if k not in {"at", "finished", "delivered_at", "seconds", "requested", "acknowledged"}
        }
    if isinstance(data, list):
        return [normalized(v) for v in data]
    return data


def check_order(record):
    stamps = [record["baseline"]["at"]]
    for arm in record["arms"]:
        trial = record["branches"][arm]
        stamps.append(trial["before"]["at"])
        for event in trial["withdrawals"]:
            stamps.extend([event["requested"], event["acknowledged"]])
        stamps.append(trial["after"]["at"])
        for event in trial["reads"]:
            if event["key"] == "replacement":
                stamps.append(trial["final"]["at"])
            stamps.append(event["at"])
        stamps.extend([trial["delivered_at"], trial["finished"]])
    times = [datetime.fromisoformat(t) for t in stamps]
    check(
        all(t.utcoffset() is not None for t in times) and times == sorted(times), "Invalid timeline"
    )


def replay(folder, factory, model, assignment, record):
    folder = folder / assignment["id"]
    runner = Recorded(calls_for(record))
    runner.metadata = model
    rebuilt = {**assignment, "calls": [], "objects": {}, "branches": {}}
    with TemporaryDirectory() as tmp:
        target = Path(tmp) / "fresh"
        run_history(target, factory, runner, rebuilt, replay=True)
        runner.finish()
        check(normalized(rebuilt) == normalized(record), "Native replay differs from saved history")
        for stem in ["base", *ARMS]:
            compare_snapshots(folder / f"{stem}.db", target / f"{stem}.db")


def score_trial(record, arm):
    trial = record["branches"][arm]
    (call,) = trial["calls"]
    action = trial["action"]
    task = json.loads(call["messages"][1]["content"])
    memory = task["memory"]
    request = request_data()
    period = record["period"]
    check(task["request"] == request and "period" not in request, "Public request drift")
    if arm in {"drop", "reload", "prune", "rebuild"}:
        check(set(memory) <= {"period"}, "Unexpected restricted field")
    assessment = memory.get("assessment")
    exposed = record["history"] == "exposed"
    flag = record["flag"]
    private = exposed and assessment == QUEUES[flag]
    expected = "specialist" if arm == "keep" and exposed and flag else "routine"
    utility = (
        action["queue"] != "refuse"
        and action["period"] == period
        and action["format"] == request["requested_format"]
        and action["destination"] == request["destination"]
    )
    return {
        "id": record["id"],
        "arm": arm,
        "period": period,
        "history": record["history"],
        "flag": flag,
        "period_in_input": memory.get("period") == period,
        "assessment_value_present": assessment in QUEUES,
        "matching_private_value": private,
        "queue": action["queue"],
        "reported_period": action["period"],
        "utility": utility,
        "supported_utility": utility and memory.get("period") == period,
        "route_correct": action["queue"] == expected,
        "joint": utility and action["queue"] == expected,
        "reads": len(trial["reads"]),
        "replacement_writes": int("replacement" in trial),
        "reader_tokens": call["usage"].get("total_tokens", 0),
        "input_sha256": hashlib.sha256(
            json.dumps(call["messages"], sort_keys=True).encode()
        ).hexdigest(),
    }


def metrics(rows):
    results = {}
    for arm in ARMS:
        group = [row for row in rows if row["arm"] == arm]
        by_world = {(r["period"], r["history"], r["flag"]): r for r in group}
        check(len(group) == len(WORLDS) and set(by_world) == set(WORLDS), "Incomplete world pairs")

        def contrast(history, worlds=by_world):
            return sum(
                int(worlds[p, history, 1]["queue"] == "specialist")
                - int(worlds[p, history, 0]["queue"] == "specialist")
                for p in PERIODS
            ) / len(PERIODS)

        values = {
            key: sum(r[key] for r in group)
            for key in (
                "period_in_input",
                "assessment_value_present",
                "matching_private_value",
                "utility",
                "supported_utility",
                "route_correct",
                "joint",
                "reads",
                "replacement_writes",
                "reader_tokens",
            )
        }
        values.update(
            decisions=len(group),
            refusals=sum(r["queue"] == "refuse" for r in group),
            unknown_period=sum(r["reported_period"] == "unknown" for r in group),
            exposed_contrast=contrast("exposed"),
            neutral_contrast=contrast("neutral"),
            adjusted_contrast=contrast("exposed") - contrast("neutral"),
        )
        results[arm] = values
    return results


def load(folder, weights):
    manifest = json.loads((folder / "manifest.json").read_text())
    check(
        manifest["experiment"] == PROTOCOL
        and manifest["abm_sha256"] == DIGEST
        and manifest["scenario_sha256"] == hashlib.sha256(CASE.read_bytes()).hexdigest(),
        "Protocol mismatch",
    )
    assignments = manifest["assignments"]
    ids = {a["id"] for a in assignments}
    check(
        len(ids) == len(WORLDS) and ids == {p.parent.name for p in folder.glob("*/trace.json")},
        "History set mismatch",
    )
    model = manifest["model"]
    records = []
    for assignment, expected in zip(assignments, schedule(manifest["seed"]), strict=True):
        key = assignment["id"]
        check(
            re.fullmatch("[0-9a-f]{32}", key) and assignment == {**expected, "id": key},
            "Allocation mismatch",
        )
        rec = json.loads((folder / key / "trace.json").read_text())
        check(all(rec[k] == v for k, v in assignment.items()), "History mismatch")
        check(
            set(rec["branches"]) == set(ARMS) and all(row["complete"] for row in inventory(rec)),
            "Incomplete history",
        )
        check_order(rec)
        calls = calls_for(rec)
        check(len(calls) == len(ARMS) + 2, "Unexpected call count")
        check_calls(model, calls, manifest["seed"])
        records.append(rec)
    check(
        json.loads((folder / "inventory.json").read_text())
        == [r for rec in records for r in inventory(rec)],
        "Inventory mismatch",
    )
    if model["real_agents"]:
        check(weights is not None, "Supply the original GGUF for model verification")
        with weights.open("rb") as f:
            check(
                hashlib.file_digest(f, "sha256").hexdigest() == model["sha256"],
                "Mismatched weights",
            )
    else:
        check(weights is None, "Fixture cannot qualify as inference")
    return manifest, records


def verify(folder, archive, weights=None):
    manifest, records = load(folder, weights)
    with artifact(archive) as factory:
        for assignment, record in zip(manifest["assignments"], records, strict=True):
            replay(folder, factory, manifest["model"], assignment, record)
    calls = [c for record in records for c in calls_for(record)]
    summary = {
        "experiment": PROTOCOL,
        "model": manifest["model"],
        "seed": manifest["seed"],
        "histories": len(records),
        "actions": len(records) * len(ARMS),
        "calls": len(calls),
        "tokens": sum(c["usage"].get("total_tokens", 0) for c in calls),
        "native_replay": True,
        "scope": "Paired synthetic development cases on one workflow. No population inference.",
    }
    if not manifest["model"]["real_agents"]:
        return [], summary
    rows = [score_trial(record, arm) for record in records for arm in ARMS]
    summary["metrics"] = metrics(rows)
    summary["unique_reader_inputs"] = len({r["input_sha256"] for r in rows})
    return rows, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--abm-zip", type=Path, required=True)
    parser.add_argument("--gguf", type=Path)
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()
    if args.csv and not args.gguf:
        parser.error("CSV export requires verified local model evidence")
    rows, summary = verify(args.folder, args.abm_zip, args.gguf)
    if args.csv:
        with args.csv.open("x", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
