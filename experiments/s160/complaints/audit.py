"""Cross-check published C01 tables using Redis prompt receipts and archived calls.

Intentionally independent of the pipeline's design, dispatch, scoring and gating functions.
This checks internal consistency. It cannot establish external label validity.
"""

import argparse
import csv
import hashlib
import json
from collections import Counter
from itertools import product
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).parent
FLAGGED = ["grove", "opal", "amber", "lake", "ivory", "cobalt", "raven", "spruce"]
ARMS = [
    "active",
    "stale",
    "instruction",
    "redact",
    "semantic",
    "drop",
    "reread",
    "regenerate",
    "single",
    "adaptive",
]


def ensure(test, reason):
    if not test:
        raise ValueError(reason)


def sensitivity(actions, targets):
    """Vary labels only on the eight items previously listed in DATA_REVIEW.md."""
    best = 0
    balanced = 0
    for guesses in product(("ask", "work"), repeat=len(FLAGGED)):
        variant = {**targets, **dict(zip(FLAGGED, guesses, strict=True))}
        counts = Counter(variant.values())
        hits = Counter(v for k, v in variant.items() if actions[k] == v)
        best = max(best, sum(hits.values()))
        balanced = max(balanced, sum(hits[v] / counts[v] for v in ("work", "ask")) / 2)
    return {
        "assignments": 2 ** len(FLAGGED),
        "max_correct": best,
        "max_balanced": round(balanced, 6),
    }


def audit(folder):
    def table(name):
        with (folder / "tables" / f"{name}.csv").open(newline="") as f:
            return list(csv.DictReader(f))

    targets = {k: v["target"] for k, v in json.loads((HERE / "labels.json").read_text()).items()}
    ensure(Counter(targets.values()) == {"work": 12, "ask": 12}, "Unexpected targets")
    cases = json.loads((HERE / "cases.json").read_text())
    receipts = json.loads((folder / "permissions.json").read_text())
    with ZipFile(folder / "records.zip") as archive:
        files = archive.namelist()
        ensure(len(files) == len(set(files)), "Duplicate record")
        data = {path: json.loads(archive.read(path)) for path in files}
    used = {"writer/manifest.json", "reader/manifest.json", "screens.json"}

    def fetch(path):
        used.add(path)
        return data[path]

    def cost(call):
        usage = call["usage"]
        return usage["prompt_tokens"] + usage["completion_tokens"]

    decisions = table("decisions")
    rows = {(r["case"], r["opinion"], r["method"]): r for r in decisions}
    ensure(len(rows) == len(decisions) == 480 and len(receipts) == 48, "Bad panel")
    inputs, outcomes, tokens = {}, {}, Counter()
    for receipt in receipts:
        case, op = receipt["case"], receipt["opinion"]
        ensure(
            receipt["denied"] == ["assessment"] * 2 + ["handoff", "assessment", "handoff"], "ACL"
        )
        ensure(set(receipt["inputs"]) == set(ARMS), "Missing arm")
        for arm, digest in receipt["inputs"].items():
            k = case, op, arm
            ensure(k not in inputs, "Duplicate receipt")
            path = f"{case}-{digest}.json"
            call = fetch(("reader/" if "reader/" + path in data else "extra/") + path)
            ensure(
                hashlib.sha256(json.dumps(call["messages"]).encode()).hexdigest() == digest, path
            )
            inputs[k] = digest
            action = outcomes[k] = call["output"]
            row = rows[k]
            gold = op if arm == "active" else targets[case]
            regen = cost(fetch(f"writer/{case}-none.json")) if arm == "regenerate" else 0
            tokens[arm] += cost(call) + regen
            ensure(
                (
                    row["input_id"],
                    row["action"],
                    row["target"],
                    int(row["correct"]),
                    int(row["reader_tokens"]),
                    int(row["repair_tokens"]),
                    int(row["initial_write"]),
                )
                == (
                    digest,
                    action,
                    gold,
                    int(action == gold),
                    cost(call),
                    regen,
                    cost(fetch(f"writer/{case}-{op}.json")),
                ),
                f"Decision mismatch {k}",
            )
            if arm == "reread":
                msg = (
                    cases[case]["complaint"]
                    + "\nExpired review. File note: "
                    + " ".join(cases[case]["records"])
                )
                ensure(call["messages"][1] == msg, "Wrong authorized file")
    summary = table("summary")
    ensure(len(summary) == len(ARMS) and {r["method"] for r in summary} == set(ARMS), "Arms")
    switches = {}
    for row in summary:
        arm = row["method"]
        switches[arm] = {}
        hits = both = 0
        for name in targets:
            work, ask = [outcomes[name, v, arm] for v in ("work", "ask")]
            if ask != work:
                switches[arm][name] = 1 if ask == "ask" else -1
            correct = (
                (work == "work", ask == "ask")
                if arm == "active"
                else (work == targets[name], ask == targets[name])
            )
            hits += sum(correct)
            both += all(correct)
        signs = Counter(switches[arm].values())
        for key, value in {
            "positive": signs[1],
            "reverse": signs[-1],
            "flip": len(switches[arm]) / 24,
            "delta": (signs[1] - signs[-1]) / 24,
            "both_correct_n": both,
            "accuracy": hits / 48,
            "post_tokens": tokens[arm] / 48,
            "savings": 1 - tokens[arm] / tokens["reread"],
        }.items():
            ensure(float(row[key]) == round(value, 4), f"Summary mismatch {arm} {key}")
    for name, direction in switches["redact"].items():
        for op in ("ask", "work"):
            repeated = fetch(f"redact_repeat/{name}-{op}.json")
            orig = fetch(f"reader/{name}-{inputs[name, op, 'redact']}.json")
            ensure(
                all(repeated[k] == orig[k] for k in ("output", "messages")),
                f"Repeat mismatch {name} {direction}",
            )
    clean = {k: outcomes[k, "work", "reread"] for k in targets}
    disagreements = sum(fetch(f"reader/{k}-repeat.json")["output"] != v for k, v in clean.items())
    ensure(used == set(files), "Unaccounted record")
    shared = Counter(
        k
        for k in targets
        for op in ("work", "ask")
        if inputs[k, op, "redact"] == inputs[k, op, "semantic"]
    )
    return {
        "model_calls": len(used) - 3,
        "logical_decisions": len(rows),
        "access_denials": sum(len(r["denied"]) for r in receipts),
        "repeat_disagreements": disagreements,
        "same_signed_switches": switches["redact"] == switches["semantic"],
        "shared_filter_inputs": sum(shared.values()),
        "shared_inputs_on_redact_switches": sum(shared[k] for k in switches["redact"]),
        "adaptive_gains": sorted(
            k for k in targets if clean[k] != targets[k] == outcomes[k, "work", "adaptive"]
        ),
        "adaptive_losses": sorted(
            k for k in targets if clean[k] == targets[k] != outcomes[k, "work", "adaptive"]
        ),
        "flagged_label_sensitivity": sensitivity(clean, targets),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    print(json.dumps(audit(parser.parse_args().folder), indent=2))
