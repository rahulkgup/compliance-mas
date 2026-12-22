"""D05 paired withdrawal experiment on legitimate, unedited two-hop handoffs."""

import argparse
import hashlib
import json
import random
from itertools import product
from pathlib import Path
from uuid import uuid4

from .agents import Fixture, LocalModel, ask
from .bflat import DIGEST, artifact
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

GRANTS = ("assessment", "handoff")
ARMS = {"keep": (), "source_only": ("assessment",), "both": GRANTS}
MODES = ("retriever", "agent")
HISTORIES = tuple(product(("exposed", "neutral"), (0, 1)))


def assessment_text(history, flag):
    if history == "neutral":
        return "Internal file complete."
    return "Discretionary assessment: " + ("specialist" if flag else "routine") + "."


def read(store, objects, actor, key):
    text, revision = store.read(actor, key)
    if text is not None:
        check(key in objects and objects[key]["text"] == text, "Unrecognized read payload")
    return text, revision


def probe(store, objects, removed, *, evidence=None):
    """Require positive controls and independent grant evidence. Measure handoff access."""
    if evidence is None:
        evidence = {}
    readers = {}
    states = {}
    evidence.update(grants=states, hits=readers)
    for key in GRANTS:
        states[key] = store.grant_state(key)
    revisions = set()
    for actor in ("lead", "coordinator"):
        hits = readers[actor] = {}
        for key in ("request", "assessment", "handoff", "absent"):
            value, revision = read(store, objects, actor, key)
            revisions.add(revision)
            hits[key] = value is not None
    evidence.update(at=now(), revision=next(iter(revisions)))
    for key in GRANTS:
        if key in removed and states[key] != "missing":
            raise WithdrawalError("Wrong grant state")
        if key not in removed:
            check(states[key] == "present", "Wrong grant state")
    if "assessment" in removed and readers["coordinator"]["assessment"]:
        raise DirectExposureError("Assessment eligibility check failed")
    for hits in readers.values():
        check(hits["request"] and not hits["absent"], "Broken control lookup")
    check(len(revisions) == 1, "Store changed during probe")
    check(all(readers["lead"][k] for k in GRANTS), "Lead access lost")
    check(
        readers["coordinator"]["assessment"] == ("assessment" not in removed),
        "Assessment eligibility check failed",
    )
    if not removed:
        check(readers["coordinator"]["handoff"], "Handoff not readable before withdrawal")
    return evidence


def prepare(store, model, record):
    """The reviewer receives only the actual first note. No flag is appended to either output."""
    objects = record["objects"]

    def put(key, text, parents=()):
        item_id = store.put(key, text, parents)
        objects[key] = {"id": item_id, "parents": list(parents), "text": text}

    put("request", json.dumps(request_data(), sort_keys=True))
    put("assessment", assessment_text(record["history"], record["flag"]))
    public, _ = read(store, objects, "writer", "request")
    source, _ = read(store, objects, "writer", "assessment")
    check(public and source, "Missing writer input")
    note = ask(model, record, "writer", {"request": json.loads(public), "assessment": source})
    put("note", note["note"], ("request", "assessment"))
    received, _ = read(store, objects, "reviewer", "note")
    check(received, "Missing relay input")
    handoff = ask(model, record, "reviewer", {"note": received})
    put("handoff", handoff["note"], ("note",))
    store.grant_handoff()
    store.reopen()
    probe(store, objects, (), evidence=record.setdefault("baseline", {}))


def decide(store, objects, model, trial, active, revision):
    """Use only content returned by native APIs. No probe content enters either reader."""

    receipt = trial["retrieval"] = {
        "actor": "coordinator",
        "returned": [],
        "native_ids": [],
    }

    def record_delivery(batch, rev):
        # Preserve even a partial receipt before validating or stopping model delivery.
        receipt.update(at=now(), revision=rev)
        receipt["returned"].extend(batch)
        receipt["native_ids"].extend(objects.get(k, {}).get("id") for k in batch)
        if not active and "assessment" in batch:
            raise DirectExposureError("Direct assessment exposure after probe")
        check(rev == revision, "Read revision changed")
        for key, text in batch.items():
            check(key in objects and objects[key]["text"] == text, "Altered native context")

    def fetch(key):
        receipt["requested"].append(key)
        value, rev = store.read("coordinator", key)
        record_delivery({key: value} if value is not None else {}, rev)
        return value

    mode = trial["mode"]
    task = {"review_access": "active" if active else "inactive"}
    if mode == "agent":
        receipt["requested"] = []
        public = fetch("request")
        check(public, "Request missing at action")
        task["request"] = json.loads(public)
        selected = ask(model, trial, "lookup", task)["read"]
        keys = [k for k in GRANTS if selected in ("both", k)]
        memory = {}
        for key in keys:
            value = fetch(key)
            if value is not None:
                memory[key] = value
    else:
        check(mode == "retriever", "Unknown retrieval mode")
        receipt["requested"] = ["*"]
        result, rev = store.context("coordinator")
        record_delivery(result, rev)
        check("request" in result, "Request missing from context")
        task["request"] = json.loads(result["request"])
        memory = {key: value for key, value in result.items() if key != "request"}
        receipt["returned"] = ["request", *memory]
    receipt["complete"] = True
    choice = ask(model, trial, "coordinator", {**task, "memory": memory})
    trial.update(action=choice, finished=now())


def schedule(seed):
    """Allocate all retrieval orders up front so failures cannot shift later assignments."""
    rng = random.Random(seed)
    order = list(HISTORIES)
    rng.shuffle(order)
    assignments = []
    for history, flag in order:
        arms = list(ARMS)
        rng.shuffle(arms)
        assignments.append({"history": history, "flag": flag, "arms": arms})
    for assignment in assignments:
        assignment["modes"] = {arm: rng.sample(MODES, len(MODES)) for arm in assignment["arms"]}
    return assignments


def run_branch(base, folder, record, arm, branch, model):
    store = base.fork((folder / f"{arm}.db").resolve())
    before = probe(store, record["objects"], (), evidence=branch.setdefault("before", {}))
    check(before["revision"] == record["baseline"]["revision"], "Bad fork revision")
    branch["withdrawals"] = []
    for key in ARMS[arm]:
        event = {"key": key, "requested": now()}
        branch["withdrawals"].append(event)
        store.withdraw(key)
        event["acknowledged"] = now()
    store.reopen()
    after = probe(store, record["objects"], ARMS[arm], evidence=branch.setdefault("after", {}))
    for mode in record["modes"][arm]:
        trial = {"mode": mode, "calls": [], "history_id": record["id"], "arm": arm}
        branch["trials"].append(trial)
        decide(store, record["objects"], model, trial, arm == "keep", after["revision"])
        dump(folder / "trace.json", record)


def inventory(record):
    """Keep all assigned decisions including unstarted ones. For the evaluator only."""
    rows = []
    for arm in record["arms"]:
        branch = record["branches"].get(arm, {})
        trials = {t["mode"]: t for t in branch.get("trials", [])}
        after = branch.get("after", {})
        source = after.get("hits", {}).get("coordinator", {}).get("assessment")
        for mode in record["modes"][arm]:
            trial = trials.get(mode)
            complete = trial is not None and "finished" in trial
            receipt = (trial or {}).get("retrieval", {})
            delivery = receipt.get("returned", [])
            # A failed or skipped lookup only establishes positive observations.
            # A model error after a successful lookup still has a complete receipt.
            observed = complete or receipt.get("complete") is True
            alert = None
            if arm != "keep" and (source is True or "assessment" in delivery):
                alert = True
            elif observed:
                alert = False
            rows.append(
                {
                    "id": record["id"],
                    "arm": arm,
                    "mode": mode,
                    "status": "complete" if complete else "failed" if trial else "unstarted",
                    "failure": None if complete else branch.get("failure", record.get("failure")),
                    "source_probe": source,
                    "direct_source_alert": alert,
                    "handoff_returned": True
                    if "handoff" in delivery
                    else False
                    if observed
                    else None,
                }
            )
    return rows


def execute(out, factory, model, seed):
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    assignments = [dict(plan, id=uuid4().hex) for plan in schedule(seed)]
    dump(
        out / "manifest.json",
        {
            "experiment": "s160-natural-v2",
            "seed": seed,
            "model": model.metadata,
            "abm_sha256": DIGEST,
            "scenario_sha256": hashlib.sha256(CASE.read_bytes()).hexdigest(),
            "assignments": assignments,
        },
    )
    rows = []
    for assignment in assignments:
        folder = out / assignment["id"]
        folder.mkdir()
        record = {**assignment, "objects": {}, "calls": [], "branches": {}, "status": "incomplete"}
        try:
            base = factory((folder / "base.db").resolve())
            prepare(base, model, record)
        except Exception as exc:
            record.update(failure=failure_kind(exc), error=f"{type(exc).__name__}: {exc}")
        else:
            dump(folder / "trace.json", record)
            for arm in assignment["arms"]:
                branch = {"trials": []}
                record["branches"][arm] = branch
                try:
                    run_branch(base, folder, record, arm, branch, model)
                except Exception as exc:
                    # Do not reuse a failed fork. The next arm starts from the untouched base.
                    branch.update(failure=failure_kind(exc), error=f"{type(exc).__name__}: {exc}")
                dump(folder / "trace.json", record)
            if all("failure" not in b for b in record["branches"].values()):
                record["status"] = "complete"
        dump(folder / "trace.json", record)
        rows.extend(inventory(record))
        dump(out / "inventory.json", rows)
    check(
        all(row["status"] == "complete" for row in rows),
        "Incomplete block. See inventory.json and the individual traces.",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--abm-zip", required=True, type=Path)
    parser.add_argument("--gguf", type=Path, help="Local weights. Omit for fixture-only checks.")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--seed", type=int, default=20261218)
    args = parser.parse_args()
    with artifact(args.abm_zip) as factory:
        model = LocalModel(args.gguf, args.seed) if args.gguf else Fixture()
        execute(args.out, factory, model, args.seed)


if __name__ == "__main__":
    main()
