"""Recount visible C05 prompts from scratch without the design or scoring code."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path


def require(test, description):
    if not test:
        raise ValueError(description)


def visible(user):
    """Read request and ledger from the user message only."""
    lines = user.splitlines()
    require(lines[0] == "ID | merchant | weekday", "Bad ledger header")
    ledger = {}
    for line in lines[1:5]:
        key, shop, day = line.split(" | ")
        ledger[key] = (shop, day)
    require(len(ledger) == 4, "Expected four distinct IDs")
    if lines[5].startswith("Copy exactly: "):
        return "copy", lines[5].removeprefix("Copy exactly: "), ledger
    require(lines[5] == "Disputed merchant | weekday", "Missing request header")
    shop, day = lines[6].split(" | ")
    shops = {k for k, p in ledger.items() if p[0] == shop}
    days = {k for k, p in ledger.items() if p[1] == day}
    common = shops & days
    if "?" in (shop, day):
        kind, tool = "missing", "clarify"
    elif len(common) > 1:
        kind, tool = "multiple", "clarify"
    elif common:
        kind, tool = "unique", "investigate " + next(iter(common))
    else:
        require(bool(shops) == bool(days), "Unexpected partial absence")
        kind, tool = ("split" if shops else "absent"), "lookup"

    def encode(values, unknown):
        return "missing" if unknown else ",".join(sorted(values)) or "none"

    task, answer = {
        "IDs matching merchant only?": ("merchant", encode(shops, shop == "?")),
        "IDs matching weekday only?": ("weekday", encode(days, day == "?")),
        "IDs matching both fields on the same row?": ("both", encode(common, kind == "missing")),
        "Tool?": ("tool", tool),
    }[lines[7]]
    return (kind, task), answer, ledger


def decoded(raw, ledger):
    text = raw["answer"]
    if raw["finish"] != "stop":
        return "invalid"
    if raw["arm"] in ("tool", "id", "lookup", "clarify"):
        choices = {"investigate " + letter for letter in ledger}
        return text if text in choices | {"clarify", "lookup"} else "invalid"
    if text in ("missing", "none"):
        return text
    parts = text.split(",")
    if len(set(parts)) != len(parts) or not set(parts) <= ledger.keys():
        return "invalid"
    return text if raw["world"] == "copy" else ",".join(sorted(parts))


def recount(source, out):
    calls = [json.loads(line) for line in (source / "calls.jsonl").read_text().splitlines()]
    with (out / "calls.csv").open() as f:
        table = list(csv.DictReader(f))
    report = json.loads((out / "summary.json").read_text())
    require(len(calls) == len(table) == 112, "Wrong run size")
    seen = {}
    successes = Counter()
    cold = 0
    blocks = defaultdict(dict)
    # Exploratory only. Count occurrences once per ID reasoning response.
    extra_letters = Counter()
    anomalies = Counter()
    for n, (raw, row) in enumerate(zip(calls, table, strict=True), 1):
        label, target, ledger = visible(raw["messages"][1]["content"])
        world, arm = raw["world"], raw["arm"]
        require(label == ("copy" if world == "copy" else (world, arm)), "Wrong prompt label")
        actual = decoded(raw, ledger)
        require(
            raw["index"] == int(row["index"]) == n
            and all(
                row[k] == str(raw[k]) for k in ("case", "world", "view", "arm", "cold", "answer")
            )
            and row["target"] == target
            and row["result"] == actual
            and row["correct"] == str(actual == target),
            f"Call disagreement at {n}",
        )
        key = raw["rendered"]
        if raw["cold"]:
            cold += actual != "invalid" and seen[key] == raw["answer"]
            continue
        require(key not in seen, "Duplicate main prompt")
        seen[key] = raw["answer"]
        successes[arm] += actual == target
        if arm in ("merchant", "weekday", "both") and raw["answer"] not in ("none", "missing"):
            letters = raw["answer"].split(",")
            extra = set(letters) - ledger.keys()
            duplicate = len(set(letters)) != len(letters)
            if extra:
                extra_letters.update(sorted(extra))
                anomalies["unlisted"] += 1
                anomalies["all_unlisted_are_merchant_initials"] += extra <= {
                    shop[0] for shop, _ in ledger.values()
                }
                anomalies["also_weekday_initial"] += bool(
                    extra & {day[0] for _, day in ledger.values()}
                )
            if duplicate:
                anomalies["duplicate"] += 1
                anomalies["duplicate_and_unlisted"] += bool(extra)
        if world != "copy":
            block = blocks[raw["case"], world, raw["view"]]
            block[arm] = actual
            block[arm + "_ok"] = actual == target
            block[arm + "_wanted"] = target
    require(
        len(seen) == 108 and len(blocks) == 20 and report["cold_agreement"] == cold, "Bad inventory"
    )
    copy_counts = {
        k: successes[k]
        for k in ("id", "clarify", "lookup", "pair", "empty", "single", "unavailable")
    }
    require(report["copies"] == copy_counts, "Copy mismatch")
    with (out / "files.csv").open() as f:
        files = list(csv.DictReader(f))
    derived = Counter()
    worlds = defaultdict(Counter)
    errors = Counter()
    masked = defaultdict(Counter)
    for row in files:
        block = blocks.pop((int(row["case"]), row["world"], row["view"]))
        for arm in ("merchant", "weekday", "both", "tool"):
            require(
                row[arm] == block[arm] and row[arm + "_ok"] == str(block[arm + "_ok"]),
                "Query mismatch",
            )
            worlds[arm][row["world"]] += block[arm + "_ok"]
        require(
            row["expected_tool"] == block["tool_wanted"]
            and row["expected_set"] == block["both_wanted"],
            "Wrong target",
        )
        pair = (block["merchant"], block["weekday"])
        if "invalid" in pair or "missing" in pair:
            intersection = "invalid" if "invalid" in pair else "missing"
        else:
            left, right = (set(x.split(",")) - {"none"} for x in pair)
            intersection = ",".join(sorted(left & right)) or "none"
        require(row["intersection"] == intersection, "Derived ID mismatch")
        derived["intersection"] += intersection == block["both_wanted"]
        worlds["intersection"][row["world"]] += intersection == block["both_wanted"]
        require(
            row["intersection_ok"] == str(intersection == block["both_wanted"]),
            "Wrong intersection score",
        )
        for key, value in (("joint_rule", block["both"]), ("fields_rule", intersection)):
            if value == "invalid":
                tool = "invalid"
            elif value == "none":
                tool = "lookup"
            elif len(value) == 1:
                tool = "investigate " + value
            else:
                tool = "clarify"
            require(
                row[key] == tool and row[key + "_ok"] == str(tool == block["tool_wanted"]),
                "Derived action mismatch",
            )
            derived[key] += tool == block["tool_wanted"]
            worlds[key][row["world"]] += tool == block["tool_wanted"]
            masked[row["world"]][key] += (
                tool == block["tool_wanted"] and value != block["both_wanted"]
            )
        for k in ("tool", "joint_rule", "fields_rule"):
            errors[k] += row[k].startswith("investigate ") and row[k] != block["tool_wanted"]
    require(not blocks, "Missing files")
    for world, counts in masked.items():
        totals = report["conditions"][world]
        require(
            totals["joint_rule_correct_set_wrong"] == counts["joint_rule"]
            and totals["fields_rule_correct_intersection_wrong"] == counts["fields_rule"],
            "Wrong number of correct actions based on incorrect evidence",
        )
    for key, count in errors.items():
        require(
            count == report["metrics"][key]["wrong_investigations"], "Wrong investigation count"
        )
    controls = (
        cold == 4
        and sum(copy_counts.values()) == 28
        and all(successes[a] == 20 for a in ("merchant", "weekday", "both"))
    )
    require(
        report["expand"]
        == {
            "tool": controls and successes["tool"] == 20,
            "joint_rule": controls and derived["joint_rule"] == 20,
        },
        "Wrong decision",
    )
    for arm in ("merchant", "weekday", "both", "tool", "intersection", "joint_rule", "fields_rule"):
        require(
            report["metrics"][arm]["correct"] == successes[arm] + derived[arm]
            and report["metrics"][arm]["by_world"] == dict(worlds[arm]),
            "Total mismatch",
        )
    return {
        "main": len(seen),
        "repeats": len(calls) - len(seen),
        "files": len(files),
        "verified": True,
        "exploratory_id_queries": {
            "unlisted_letters": dict(extra_letters),
            "counts": dict(anomalies),
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    print(json.dumps(recount(**vars(parser.parse_args())), indent=2))
