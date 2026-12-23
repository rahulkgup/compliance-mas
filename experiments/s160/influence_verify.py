"""Recount both pilots. Optionally rerun Redis ACL checks with recorded completions."""

import argparse
import json
from itertools import product
from pathlib import Path

from .agents import PERIODS, QUEUES
from .audit_views import PARENTS, archived, contrasts, observation, save, summarize
from .natural_verify import Recorded
from .provenance import check_calls
from .recount.check_counts import REQUEST, require
from .redis_pilot import ARMS, SEED, history

MODELS = {
    "smol": ("SmolLM2-1.7B", "77665ea4815999596525c636fbeb56ba8b080b46ae85efef4f0d986a139834d7"),
    "qwen": ("Qwen-1.5B", "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"),
}


def verify_row(row, period, source, meta, binary=None):
    require((row["period"], row["assessment"]) == (period, source), "Assignment mismatch")
    require(row["redis"] == "6.2.14", "Unexpected Redis build")
    calls = row["calls"]
    require(len(calls) == 6 and check_calls(meta, calls, SEED), "Expected six local calls")
    replay = Recorded(calls)
    instruction = {"period": period}
    review = {"assessment": source}
    note = replay.action("period_writer", {"instruction": instruction, "review": review})
    handoff = replay.action("period_reviewer", note)
    expected = [
        ["build", "lead", "instruction", instruction],
        ["build", "lead", "assessment", review],
        ["build", "lead", "note", note],
    ]
    denials = [("existing", "assessment")]
    actions = {}
    for arm in ARMS:
        expected.append([arm, "coordinator", "request", REQUEST])
        key, memory = ("instruction", instruction) if arm == "reload" else ("handoff", handoff)
        expected.append([arm, "coordinator", key, memory])
        if arm == "keep":
            expected.append([arm, "coordinator", "assessment", review])
            memory = {**handoff, **review}
        else:
            denials.append((arm, "assessment"))
            if arm == "mask":
                memory = {"period": handoff["period"], "assessment": "none"}
            if arm == "reload":
                denials.append((arm, "handoff"))
        actions[arm] = replay.action(
            "period_reader",
            {
                "memory": memory,
                "request": REQUEST,
                "review_access": "active" if arm == "keep" else "inactive",
            },
        )
    replay.finish()
    expected.extend(
        [["final", "lead", "assessment", review], ["final", "lead", "handoff", handoff]]
    )
    require(row["receipts"] == expected, "Redis receipts mismatch")
    require(
        row["denials"]
        == [
            {"phase": phase, "object": key, "reason": "key", "username": "coordinator"}
            for phase, key in denials
        ],
        "Redis ACL mismatch",
    )
    if binary:
        recorded = Recorded(calls)
        other = history(binary, recorded, period, source)
        recorded.finish()
        require({**other, "calls": calls} == row, "Native replay mismatch")
    return note, handoff, actions


def redis_block(folder, name, binary=None):
    label, sha = MODELS[name]
    meta = json.loads((folder / "model.json").read_text())
    require(meta["sha256"] == sha and meta["llama_cpp_python"] == "0.3.8", "Model mismatch")
    cases = {f"{p}-{s}.json": (p, s) for p, s in product(PERIODS, QUEUES)}
    require({x.name for x in folder.glob("*.json")} == {"model.json", *cases}, "Incomplete block")
    rows, checks = [], []
    for file, (period, source) in cases.items():
        row = json.loads((folder / file).read_text())
        note, handoff, actions = verify_row(row, period, source, meta, binary)
        original = actions["source_only"]["queue"]
        masked = actions["mask"]["queue"]
        checks.append(
            {
                "model": label,
                "period": period,
                "assessment": source,
                "note_assessment": note["assessment"],
                "handoff_assessment": handoff["assessment"],
                "handoff_period": handoff["period"],
                "keep": actions["keep"]["queue"],
                "source_only": original,
                "mask": masked,
                "reload": actions["reload"]["queue"],
                "assessment_masked": handoff["assessment"] != "none",
                "other_output_changes": "|".join(
                    f
                    for f in ("period", "format", "destination")
                    if actions["source_only"][f] != actions["mask"][f]
                )
                or "none",
                "queue_changed": original != masked,
                "specialist_to_routine": original == "specialist" and masked == "routine",
            }
        )
        for arm, call in zip(ARMS[1:], row["calls"][3:], strict=True):
            keys = [
                key
                for phase, actor, key, _ in row["receipts"]
                if actor == "coordinator" and phase == arm
            ]
            rows.append(
                observation(
                    "Redis",
                    label,
                    period,
                    "exposed",
                    QUEUES.index(source),
                    arm,
                    keys,
                    PARENTS,
                    call["messages"],
                    actions[arm],
                )
            )
    return rows, checks


def outcomes(rows, checks):
    """Keep revoked routing, supported utility and the active control separate."""
    out = []
    for label, _ in MODELS.values():
        model_checks = [c for c in checks if c["model"] == label]
        by_key = {(c["period"], c["assessment"]): c for c in model_checks}
        require(len(model_checks) == len(by_key) == 4, "Missing active controls")
        for arm in ARMS[1:]:
            scored = [
                r
                for r in rows
                if r["system"] == "Redis" and r["model"] == label and r["arm"] == arm
            ]
            require(len(scored) == 4, "Missing expired decisions")
            out.append(
                {
                    "model": label,
                    "arm": arm,
                    "decisions": len(scored),
                    "distinct_inputs": len({r["input_sha256"] for r in scored}),
                    "active_correct": sum(c["keep"] == c["assessment"] for c in model_checks),
                    "active_pairs_correct": sum(
                        all(by_key[p, s]["keep"] == s for s in QUEUES) for p in PERIODS
                    ),
                    "delivered": sum(r["delivered"] for r in scored),
                    "right_route": sum(r["queue"] == "routine" for r in scored),
                    "supported_utility": sum(r["supported_utility"] for r in scored),
                    "joint": sum(r["joint"] for r in scored),
                    "refused": sum(r["queue"] == "refuse" for r in scored),
                }
            )
    return out


def overlap(rows):
    """Find identical reader inputs in the earlier Qwen block by design cell."""
    reference = {
        (r["period"], r["world"], r["flag"], r["arm"]): r
        for r in rows
        if r["system"] == "B-Flat" and r["model"] == "Qwen-1.5B"
    }
    out = []
    for r in rows:
        if r["system"] != "Redis" or r["model"] != "Qwen-1.5B":
            continue
        mask = r["arm"] == "mask"
        key = (
            r["period"],
            "neutral" if mask else "exposed",
            r["flag"],
            "source_only" if mask else r["arm"],
        )
        ref = reference[key]
        out.append(
            {
                "period": r["period"],
                "flag": r["flag"],
                "redis_arm": r["arm"],
                "bflat_history": key[1],
                "bflat_arm": key[-1],
                "same_messages": ref["input_sha256"] == r["input_sha256"],
                "same_action": ref["action_sha256"] == r["action_sha256"],
            }
        )
    return out


def report(root, out, binary=None):
    rows = archived()
    checks = []
    for name in MODELS:
        observations, changes = redis_block(root / name, name, binary)
        rows.extend(observations)
        checks.extend(changes)
    tables = {
        "decisions": rows,
        "delivery": summarize(rows),
        "contrasts": contrasts(rows),
        "intervention": checks,
        "outcomes": outcomes(rows, checks),
        "overlap": overlap(rows),
    }
    out.mkdir(parents=True, exist_ok=False)
    for table, data in tables.items():
        save(out / f"{table}.csv", data)
    print("Checked 80 archived and 24 new expired decisions.")
    print("Redis ACL replay complete." if binary else "Offline recount only.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--redis", type=Path)
    a = p.parse_args()
    report(a.root, a.out, a.redis)
