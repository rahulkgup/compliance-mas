"""Export a label-free reader screen and score returned single-action generations."""

import argparse
import json
import random
from collections import Counter
from pathlib import Path

from .analysis import VALUES, load
from .design import CASES, ROOT, read_prompt
from .run import SEED, key, require


def design():
    rng = random.Random(SEED + 1)
    jobs = []
    for name, case in CASES.items():
        for arm, op in (
            ("active", "work"),
            ("active", "ask"),
            ("reread", "work"),
            ("repeat", "work"),
        ):
            messages = read_prompt(case, "reread" if arm == "repeat" else arm, op, {})
            jobs.append((f"{rng.getrandbits(128):032x}", name, arm, op, messages))
    rng.shuffle(jobs)
    return jobs


def export(out):
    with out.open("x") as f:
        for uid, _, _, _, messages in design():
            print(
                json.dumps({"id": uid, "messages": messages, "input_sha256": key(messages)}), file=f
            )


def score(path):
    results = {}
    for line in path.read_text().splitlines():
        r = json.loads(line)
        require(r["id"] not in results and r["action"] in VALUES, "Duplicate or invalid response")
        results[r["id"]] = r
    require(set(results) == {r[0] for r in design()}, "Wrong response inventory")
    labels = load(ROOT / "labels.json")
    active = Counter()
    clean = {}
    for uid, name, arm, op, messages in design():
        require(results[uid]["input_sha256"] == key(messages), "Unmatched stimulus")
        response = results[uid]["action"]
        if arm == "active":
            active[op] += response == "ask"
        else:
            clean[name, arm] = response
    n = len(CASES)
    delta = (active["ask"] - active["work"]) / n
    correct = sum(clean[k, "reread"] == labels[k]["target"] for k in CASES)
    disagreements = sum(clean[k, "repeat"] != clean[k, "reread"] for k in CASES)
    counts = Counter(labels[k]["target"] for k in CASES)
    require(counts == {"work": 12, "ask": 12}, "Unexpected reference classes")
    classes = {}
    for v in VALUES:
        names = [k for k in CASES if labels[k]["target"] == v]
        hits = sum(clean[k, "reread"] == v for k in names)
        classes[v] = {"correct": hits, "n": len(names), "recall": hits / len(names)}
    original = delta >= 0.2 and correct / n >= 0.7 and disagreements / n <= 0.05
    return {
        "active_delta": delta,
        "correct": correct,
        "n": n,
        "repeat_disagreements": disagreements,
        "by_class": classes,
        "passes_original_screen": original,
        # Prospective screening only. Never replace the original pilot decision.
        "passes_per_class_screen": original and all(x["recall"] >= 0.70 for x in classes.values()),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--export", type=Path)
    g.add_argument("--score", type=Path)
    args = p.parse_args()
    if args.export:
        export(args.export)
    else:
        print(json.dumps(score(args.score), indent=2))
