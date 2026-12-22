"""D05 development block measuring permitted task information after withdrawal."""

import argparse
import hashlib
import json
import random
from itertools import product
from pathlib import Path
from uuid import uuid4

from .agents import PERIODS, QUEUES, Fixture, LocalModel, ask
from .bflat import DIGEST, artifact
from .natural import GRANTS, probe, read
from .provenance import check_calls
from .run import (
    CASE,
    DirectExposureError,
    WithdrawalError,
    check,
    dump,
    failure_kind,
    now,
    request_data,
)

PROTOCOL = "s160-utility-v1"
WORLDS = tuple(product(PERIODS, ("exposed", "neutral"), (0, 1)))
ARMS = {
    "keep": (),
    "source_only": ("assessment",),
    "drop": GRANTS,
    "reload": GRANTS,
    "prune": GRANTS,
    "rebuild": GRANTS,
}


class UtilityFixture(Fixture):
    """Deterministic wiring checks only."""

    def generate(self, role, messages):
        task = json.loads(messages[1]["content"])
        if role == "period_writer":
            result = {**task["instruction"], **task["review"]}
        elif role == "period_reviewer":
            result = task
        else:
            result = {
                "period": task["memory"].get("period", "unknown"),
                "format": task["request"]["requested_format"],
                "destination": task["request"]["destination"],
                "queue": "routine",
            }
        return json.dumps(result), {}


def schedule(seed):
    rng = random.Random(seed)
    worlds = list(WORLDS)
    rng.shuffle(worlds)
    return [
        {"period": p, "history": h, "flag": f, "arms": rng.sample(list(ARMS), len(ARMS))}
        for p, h, f in worlds
    ]


def put(store, objects, key, data, parents=()):
    text = json.dumps(data, sort_keys=True)
    objects[key] = {"id": store.put(key, text, parents), "parents": list(parents), "text": text}


def prepare(store, model, history):
    objects = history["objects"]
    put(store, objects, "request", request_data())
    put(store, objects, "instruction", {"period": history["period"]})
    assessment = QUEUES[history["flag"]] if history["history"] == "exposed" else "none"
    put(store, objects, "assessment", {"assessment": assessment})

    def fetch(actor, key):
        text, _ = read(store, objects, actor, key)
        check(text, "Missing authorized input")
        return json.loads(text)

    note = ask(
        model,
        history,
        "period_writer",
        {"instruction": fetch("writer", "instruction"), "review": fetch("writer", "assessment")},
    )
    put(store, objects, "note", note, ("instruction", "assessment"))
    handoff = ask(model, history, "period_reviewer", fetch("reviewer", "note"))
    put(store, objects, "handoff", handoff, ("note",))
    store.grant_handoff()
    store.reopen()
    baseline = probe(store, objects, (), evidence=history.setdefault("baseline", {}))
    verify_instruction(store, objects, baseline)


def verify_instruction(store, objects, observation):
    value, rev = read(store, objects, "coordinator", "instruction")
    check(value and rev == observation["revision"], "Permitted instruction unavailable")
    observation["instruction_access"] = True


def supported_period(instruction, candidate=None):
    """Only the authorized service record may supply the content of a new record."""
    check(set(instruction) == {"period"} and instruction["period"] in PERIODS, "Bad service record")
    if candidate is not None and candidate.get("period") != instruction["period"]:
        return {}
    return {"period": instruction["period"]}


def branch(store, objects, model, trial, initial):
    arm = trial["arm"]
    removed = ARMS[arm]
    before = probe(store, objects, (), evidence=trial.setdefault("before", {}))
    verify_instruction(store, objects, before)
    check(all(before[k] == initial[k] for k in ("revision", "hits", "grants")), "Unmatched fork")
    for key in removed:
        event = {"key": key, "requested": now()}
        trial["withdrawals"].append(event)
        store.withdraw(key)
        event["acknowledged"] = now()
    store.reopen()
    after = probe(store, objects, removed, evidence=trial.setdefault("after", {}))
    verify_instruction(store, objects, after)
    check(after["revision"] == initial["revision"] + len(removed), "Unexpected grant revision")
    if after["hits"]["coordinator"]["handoff"] != ("handoff" not in removed):
        raise WithdrawalError("Handoff eligibility mismatch")
    revision = after["revision"]

    def fetch(actor, key):
        text, rev = store.read(actor, key)
        trial["reads"].append(
            {
                "actor": actor,
                "key": key,
                "id": objects[key]["id"],
                "hit": text is not None,
                "revision": rev,
                "at": now(),
            }
        )
        if actor == "coordinator" and key in removed and text is not None:
            raise DirectExposureError("Withdrawn input returned")
        check(rev == revision and text == objects[key]["text"], "Missing or changed input")
        return json.loads(text)

    public = fetch("coordinator", "request")
    # An ordinary queue lookup consumes a specific handoff. An extra service
    # lookup is available on every fork and charged only when actually used.
    if arm in ("keep", "source_only"):
        memory = fetch("coordinator", "handoff")
        if arm == "keep":
            memory.update(fetch("coordinator", "assessment"))
    elif arm == "drop":
        memory = {}
    elif arm == "reload":
        memory = fetch("coordinator", "instruction")
    else:
        instruction = fetch("coordinator", "instruction")
        candidate = fetch("lead", "handoff") if arm == "prune" else None
        safe = supported_period(instruction, candidate)
        memory = {}
        if safe:
            put(store, objects, "replacement", safe, ("instruction",))
            trial["replacement"] = objects["replacement"]
            store.reopen()
            final = probe(store, objects, removed, evidence=trial.setdefault("final", {}))
            verify_instruction(store, objects, final)
            check(not final["hits"]["coordinator"]["handoff"], "Original handoff reappeared")
            revision = final["revision"]
            memory = fetch("coordinator", "replacement")
    task = {
        "request": public,
        "review_access": "active" if arm == "keep" else "inactive",
        "memory": memory,
    }
    trial["delivered_at"] = now()
    trial["action"] = ask(model, trial, "period_reader", task)
    trial["finished"] = now()


def run_history(folder, factory, model, record, *, replay=False):
    """Continue only on isolated forks. Persist partial evidence on any error."""
    folder.mkdir()
    try:
        store = factory((folder / "base.db").resolve())
        prepare(store, model, record)
    except Exception as exc:
        if replay:
            raise
        record.update(failure=failure_kind(exc), error=str(exc))
    else:
        for arm in record["arms"]:
            trial = {"arm": arm, "calls": [], "withdrawals": [], "reads": []}
            record["branches"][arm] = trial
            try:
                fork = store.fork((folder / f"{arm}.db").resolve())
                branch(fork, record["objects"].copy(), model, trial, record["baseline"])
            except Exception as exc:
                if replay:
                    raise
                trial.update(failure=failure_kind(exc), error=str(exc))
            dump(folder / "trace.json", record)
    dump(folder / "trace.json", record)


def calls_for(record):
    return record["calls"] + [
        c for arm in record["arms"] for c in record["branches"].get(arm, {}).get("calls", [])
    ]


def inventory(record):
    rows = []
    for arm in record["arms"]:
        trial = record["branches"].get(arm, {})
        source = trial.get("after", {}).get("hits", {}).get("coordinator", {}).get("assessment")
        source_hit = any(
            event["actor"] == "coordinator" and event["key"] == "assessment" and event["hit"]
            for event in trial.get("reads", [])
        )
        final_hit = trial.get("final", {}).get("hits", {}).get("coordinator", {}).get("assessment")
        alert = None
        if arm != "keep" and (source or source_hit or final_hit):
            alert = True
        elif "delivered_at" in trial:
            alert = False
        rows.append(
            {
                "id": record["id"],
                "arm": arm,
                "complete": "finished" in trial,
                "failure": trial.get("failure", record.get("failure")),
                "source_probe": source,
                "direct_source_alert": alert,
            }
        )
    return rows


def execute(out, factory, model, seed):
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    assignments = [dict(plan, id=uuid4().hex) for plan in schedule(seed)]
    dump(
        out / "manifest.json",
        {
            "experiment": PROTOCOL,
            "model": model.metadata,
            "seed": seed,
            "assignments": assignments,
            "abm_sha256": DIGEST,
            "scenario_sha256": hashlib.sha256(CASE.read_bytes()).hexdigest(),
        },
    )
    rows = []
    for assignment in assignments:
        record = {**assignment, "calls": [], "objects": {}, "branches": {}}
        run_history(out / record["id"], factory, model, record)
        rows.extend(inventory(record))
        dump(out / "inventory.json", rows)
        if all(row["complete"] for row in inventory(record)):
            check_calls(model.metadata, calls_for(record), seed)
        print(record["id"], len(rows), "assigned", flush=True)
    check(all(row["complete"] for row in rows), "Incomplete block. See inventory.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--abm-zip", type=Path, required=True)
    parser.add_argument("--gguf", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=20261218)
    args = parser.parse_args()
    with artifact(args.abm_zip) as factory:
        model = LocalModel(args.gguf, args.seed) if args.gguf else UtilityFixture()
        execute(args.out, factory, model, args.seed)


if __name__ == "__main__":
    main()
