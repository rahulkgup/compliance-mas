"""Retrospective checks on frozen development data. No model or holdout access."""

import csv
import json
from collections import Counter
from fractions import Fraction
from itertools import product
from pathlib import Path

from .complaints.audit import FLAGGED

DOCS = Path(__file__).resolve().parents[2] / "docs/icml-2027"
OPINIONS = ("work", "ask")
QUEUES = ("routine", "specialist")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def equivalence():
    """Four active, two clean and four expired binary correctness indicators."""
    differences = 0
    for outcomes in product((False, True), repeat=10):
        active = all(outcomes[:4])
        clean = all(outcomes[4:6])
        expired = all(outcomes[6:])
        differences += (active and clean and expired) != (sum(outcomes) == 10)
    return {"complete_binary_patterns": 2**10, "differences_from_all_correct": differences}


def index_rows(path, fields, expected):
    records = {}
    with path.open(newline="") as stream:
        for row in csv.DictReader(stream):
            key = tuple(row[f] for f in fields)
            require(key not in records, "Duplicate assignment")
            records[key] = row
    require(records.keys() == set(expected), "Wrong assignment inventory")
    return records


def compare(pairs, reference, targets, choices):
    """Count two post-change assignments per unit, keeping the reference paired."""
    require(pairs.keys() == reference.keys() == targets.keys() and targets, "Unmatched units")
    stats = Counter()
    a, b = choices
    for key, label in targets.items():
        pair, ref = pairs[key], reference[key]
        require(set(pair) == set(ref) == set(choices) and label in choices, "Invalid pair")
        stats["changed"] += pair[a] != pair[b]
        stats["toward"] += (pair[a], pair[b]) == (a, b)
        stats["against"] += (pair[a], pair[b]) == (b, a)
        for assigned in choices:
            correct = pair[assigned] == label
            clean = ref[assigned] == label
            side = "agree" if assigned == label else "conflict"
            stats[side] += correct
            stats["reference_" + side] += clean
            stats["gain"] += correct and not clean
            stats["loss"] += clean and not correct
    n = len(pairs)
    gap = stats["agree"] - stats["conflict"]
    if all(v in choices for pair in pairs.values() for v in pair.values()):
        require(gap == stats["toward"] - stats["against"], "Binary identity failed")
    diff_agree = stats["agree"] - stats["reference_agree"]
    diff_conflict = stats["conflict"] - stats["reference_conflict"]
    threshold = None
    if diff_agree * diff_conflict < 0:
        threshold = str(Fraction(-diff_conflict, diff_agree - diff_conflict))
    return {
        "paired_units": n,
        "agree_correct": stats["agree"],
        "conflict_correct": stats["conflict"],
        "reference_agree_correct": stats["reference_agree"],
        "reference_conflict_correct": stats["reference_conflict"],
        "changed_pairs": stats["changed"],
        "forward_pairs": stats["toward"],
        "reverse_pairs": stats["against"],
        "gains_vs_reference": stats["gain"],
        "losses_vs_reference": stats["loss"],
        "interior_crossover": threshold,
    }


def complaints():
    labels = json.loads((Path(__file__).parent / "complaints/labels.json").read_text())
    targets = {k: v["target"] for k, v in labels.items()}
    methods = (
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
    )
    rows = index_rows(
        DOCS / "c01/tables/decisions.csv",
        ("case", "method", "opinion"),
        product(targets, methods, OPINIONS),
    )
    for (key, method, opinion), r in rows.items():
        label = opinion if method == "active" else targets[key]
        require(
            r["action"] in OPINIONS
            and r["target"] == label
            and int(r["correct"]) == int(r["action"] == label),
            "Complaint label mismatch",
        )

    def actions(method):
        return {k: {o: rows[k, method, o]["action"] for o in OPINIONS} for k in targets}

    clean = actions("reread")
    require(all(len(set(pair.values())) == 1 for pair in clean.values()), "Reference varied")
    results = {m: compare(actions(m), clean, targets, OPINIONS) for m in methods if m != "active"}
    stale = actions("stale")
    variants = []
    require(len(set(FLAGGED)) == 8 and set(FLAGGED) <= targets.keys(), "Unexpected flagged cases")
    for labels in product(OPINIONS, repeat=len(FLAGGED)):
        changed = {**targets, **dict(zip(FLAGGED, labels, strict=True))}
        variants.append(compare(stale, clean, changed, OPINIONS))

    def bounds(field):
        values = [r[field] for r in variants]
        return [min(values), max(values)]

    sensitivity = {
        "assignments": len(variants),
        "stale_agree_correct_range": bounds("agree_correct"),
        "stale_conflict_correct_range": bounds("conflict_correct"),
        "stale_overall_beats_ties_loses": dict(
            Counter(
                "beats"
                if r["gains_vs_reference"] > r["losses_vs_reference"]
                else "loses"
                if r["gains_vs_reference"] < r["losses_vs_reference"]
                else "ties"
                for r in variants
            )
        ),
        "interior_crossovers": sum(r["interior_crossover"] is not None for r in variants),
    }
    return results, sensitivity


def routing():
    # Compare queue decisions only. Report the two adapters separately.
    blocks = ("rp", "fp", "rq", "fq")
    arms = ("keep", "never", "source_only", "mask", "reload")
    units = list(product(("0", "1"), ("Q1", "Q2"), ("standard", "assisted")))
    expected = ((b, a, *u, r) for b, a, u, r in product(blocks, arms, units, QUEUES))
    rows = index_rows(
        DOCS / "d05/balanced/tables/decisions.csv",
        ("block", "arm", "mapping", "period", "service", "assessment"),
        expected,
    )
    targets = {u: "routine" if u[2] == "standard" else "specialist" for u in units}
    for (_, arm, m, q, s, assignment), r in rows.items():
        target = assignment if arm == "keep" else targets[m, q, s]
        require(
            r["target"] == target
            and r["queue"] in (*QUEUES, "refuse")
            and r["route_ok"] == str(r["queue"] == target),
            "Routing label mismatch",
        )

    def actions(block, arm):
        return {u: {a: rows[block, arm, *u, a]["queue"] for a in QUEUES} for u in units}

    return {
        b: compare(actions(b, "source_only"), actions(b, "never"), targets, QUEUES) for b in blocks
    }


def review():
    results, sensitivity = complaints()
    return {
        "v5_block_check": equivalence(),
        "c01_vs_reread": results,
        "c01_flagged_sensitivity": sensitivity,
        "d05_source_only_vs_never": routing(),
    }


if __name__ == "__main__":
    print(json.dumps(review(), indent=2, sort_keys=True))
