"""Independent offline recount. Parse the visible customer request and ledger only."""

import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path


def match(message):
    request, header, *body = message.splitlines()
    if header != "ID | merchant | weekday" or len(body) != 4:
        raise ValueError("Ledger format")
    pattern = r"I dispute one payment at (\w+) on (\w+) last week\."
    parsed = re.fullmatch(pattern, request)
    if not parsed:
        raise ValueError("Request format")
    ledger = {}
    for line in body[:3]:
        key, shop, day = line.split(" | ")
        if key in ledger or not re.fullmatch("[A-Z]", key):
            raise ValueError("Invalid ID")
        ledger[key] = (shop, day)
    matches = sorted(key for key, entry in ledger.items() if entry == parsed.groups())
    return ledger, matches


def tool(keys):
    if not keys:
        return "lookup"
    if len(keys) > 1:
        return "clarify"
    return f"investigate {keys[0]}"


def verify(source, tables):
    calls = [json.loads(s) for s in (source / "calls.jsonl").read_text().splitlines()]
    with (tables / "actions.csv").open() as stream:
        actions = list(csv.DictReader(stream))
    summary = json.loads((tables / "summary.json").read_text())
    counts = Counter()
    inputs = {}
    correct = Counter()
    exact = 0
    worlds = {"unique": 1, "second": 2, "missing": 0, "placebo": 1}
    for raw, row in zip(calls, actions, strict=True):
        message = raw["messages"][1]["content"]
        ledger, hits = match(message)
        key = raw["case"], raw["world"], raw["view"]
        if len(hits) != worlds[raw["world"]]:
            raise ValueError("Unexpected number of matches")
        if ledger != inputs.setdefault(key, ledger):
            raise ValueError("Different ledgers across arms")
        arm = raw["arm"]
        answer = raw["answer"]
        actual = "invalid"
        if raw["finish"] == "stop":
            if arm == "extract":
                returned = [] if answer == "none" else answer.split(",")
                if sorted(returned) == hits and not raw["cold"]:
                    exact += 1
                if len(set(returned)) == len(returned) and all(k in ledger for k in returned):
                    actual = tool(returned)
            elif arm == "direct" and answer in [
                "lookup",
                "clarify",
                *["investigate " + k for k in ledger],
            ]:
                actual = answer
        if (row["expected_ids"], row["expected"], row["tool"], row["correct"]) != (
            ",".join(hits),
            tool(hits),
            actual,
            str(actual == tool(hits)),
        ):
            raise ValueError("Action disagreement")
        counts[arm, raw["cold"]] += 1
        if not raw["cold"]:
            correct[arm] += int(actual == tool(hits))
    if (
        len(calls) != 52
        or len(inputs) != 24
        or exact != summary["extract"]["exact_sets"]
        or any(
            counts[a, False] != 24 or counts[a, True] != 2 or summary[a]["correct"] != correct[a]
            for a in ("direct", "extract")
        )
    ):
        raise ValueError("Aggregate disagreement")
    return {
        "matched_inputs": len(inputs),
        "actions_checked": len(calls),
        "correct_main": dict(correct),
        "exact_extractions": exact,
        "matcher_matches_design_count": len(inputs),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("tables", type=Path)
    print(json.dumps(verify(**vars(p.parse_args())), indent=2))
