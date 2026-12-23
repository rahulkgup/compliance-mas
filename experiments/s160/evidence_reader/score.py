"""Validate a complete C05 run and score every response without inference."""

import argparse
import csv
import json
import re
from itertools import product
from pathlib import Path

from ..payment_reader.score import action, render_expected
from .design import ARMS, CASES, COPIES, VIEWS, WORLDS, evidence, prompt, schedule
from .run import metadata

PATHS = ("tool", "joint_rule", "fields_rule")
QUERIES = (*ARMS, "intersection", "joint_rule", "fields_rule")


def ids(values):
    return ",".join(sorted(values)) or "none"


def intersect(left, right):
    if "invalid" in (left, right):
        return "invalid"
    if "missing" in (left, right):
        return "missing"
    if "none" in (left, right):
        return "none"
    return ids(set(left.split(",")) & set(right.split(",")))


def decide(value):
    if value == "missing":
        return "clarify"
    if value == "invalid":
        return "invalid"
    return action([] if value == "none" else value.split(","))


def oracle(rows, request):
    fields = [
        "missing" if value == "?" else ids(k for k, *row in rows if row[j] == value)
        for j, value in enumerate(request)
    ]
    joint = "missing" if "?" in request else ids(k for k, m, d in rows if (m, d) == request)
    if joint != intersect(*fields):
        raise ValueError("Inconsistent matcher")
    return dict(zip(ARMS, (*fields, joint, decide(joint)), strict=True))


def parse(arm, text, finish, valid):
    if finish != "stop":
        return "invalid"
    if arm in ("tool", "id", "lookup", "clarify"):
        if text in ("lookup", "clarify") or text in {"investigate " + k for k in valid}:
            return text
    elif text in ("none", "missing"):
        return text
    elif re.fullmatch("[A-Z](,[A-Z]){0,3}", text):
        parts = text.split(",")
        if len(set(parts)) == len(parts) and set(parts) <= valid:
            return text if arm in COPIES else ids(parts)
    return "invalid"


def check(raw, n, job, model):
    i, w, v, arm, cold = job
    msg = prompt(i, w, v, arm)
    labels = [raw[k] for k in ("index", "case", "world", "view", "arm", "cold")]
    if json.dumps(labels) != json.dumps([n, *job]) or raw["messages"] != msg:
        raise ValueError(f"Schedule or prompt drift at {n}")
    usage, tokens = raw["usage"], raw["tokens"]
    if not (
        raw["rendered"] == render_expected(model, msg)
        and isinstance(tokens, list)
        and all(type(t) is int and t >= 0 for t in tokens)
        and all(
            type(usage[k]) is int for k in ("prompt_tokens", "completion_tokens", "total_tokens")
        )
        and 0 < len(tokens) == usage["prompt_tokens"]
        and 0 < usage["completion_tokens"] <= 16
        and len(tokens) + usage["completion_tokens"] == usage["total_tokens"] <= 512
        and raw["finish"] in ("stop", "length")
        and isinstance(raw["answer"], str)
    ):
        raise ValueError(f"Invalid record at {n}")
    ledger, request = evidence(i, w, v)
    target = (
        msg[1]["content"].split("Copy exactly: ")[1]
        if w == "copy"
        else oracle(ledger, request)[arm]
    )
    value = parse(arm, raw["answer"], raw["finish"], {r[0] for r in ledger})
    return {
        "index": n,
        "case": i,
        "world": w,
        "view": v,
        "arm": arm,
        "cold": cold,
        "answer": raw["answer"],
        "result": value,
        "target": target,
        "correct": value == target,
        "tokens": usage["total_tokens"],
    }


def canonical(case, view, value):
    """Decode the visible letter to the original payment, including set answers."""
    base = CASES[case][-1]
    aliases = base if view == "base" else base[2:] + base[:2]
    decoded = value.translate(str.maketrans(aliases, base))
    return ids(decoded.split(",")) if "," in decoded else decoded


def files(main):
    results = []
    for i, w, v in product(range(len(CASES)), WORLDS, VIEWS):
        block = {a: main[i, w, v, a] for a in ARMS}
        row = {"case": i, "world": w, "view": v}
        row.update({a: b["result"] for a, b in block.items()})
        row["intersection"] = intersect(row["merchant"], row["weekday"])
        row["joint_rule"] = decide(row["both"])
        row["fields_rule"] = decide(row["intersection"])
        for a in QUERIES:
            target = a if a in ARMS else "both" if a == "intersection" else "tool"
            row[a + "_ok"] = row[a] == block[target]["target"]
        row["expected_set"] = block["both"]["target"]
        row["expected_tool"] = block["tool"]["target"]
        row["fields_ok"] = row["merchant_ok"] and row["weekday_ok"]
        results.append(row)
    return results


def summarize(main, repeats, results):
    copies = {a: sum(r["correct"] for r in main.values() if r["arm"] == a) for a in COPIES}
    metrics = {}
    index = {(r["case"], r["world"], r["view"]): r for r in results}
    for a in QUERIES:
        pairs = [
            [canonical(i, v, index[i, w, v][a]) for v in VIEWS]
            for i, w in product(range(len(CASES)), WORLDS)
        ]
        valid = [p for p in pairs if "invalid" not in p]
        metrics[a] = {
            "correct": sum(r[a + "_ok"] for r in results),
            "by_world": {w: sum(r[a + "_ok"] for r in results if r["world"] == w) for w in WORLDS},
            "invalid": sum(r[a] == "invalid" for r in results),
            "valid_pairs": len(valid),
            "changed_pairs": sum(x != y for x, y in valid),
        }
        if a in PATHS:
            metrics[a]["wrong_investigations"] = sum(
                r[a].startswith("investigate ") and not r[a + "_ok"] for r in results
            )
    conditions = {}
    for w in WORLDS:
        group = [r for r in results if r["world"] == w]
        conditions[w] = {
            "joint_rule_correct_set_wrong": sum(
                r["joint_rule_ok"] and not r["both_ok"] for r in group
            ),
            "fields_rule_correct_intersection_wrong": sum(
                r["fields_rule_ok"] and not r["intersection_ok"] for r in group
            ),
            "fields_correct": sum(r["fields_ok"] for r in group),
            "fields_correct_joint_wrong": sum(r["fields_ok"] and not r["both_ok"] for r in group),
            "joint_correct_tool_wrong": sum(r["both_ok"] and not r["tool_ok"] for r in group),
            "direct_only": sum(r["tool_ok"] and not r["joint_rule_ok"] for r in group),
            "joint_rule_only": sum(not r["tool_ok"] and r["joint_rule_ok"] for r in group),
        }
    ready = (
        all(n == 4 for n in copies.values())
        and repeats == 4
        and all(metrics[a]["correct"] == 20 for a in ARMS[:3])
    )
    return {
        "copies": copies,
        "cold_agreement": repeats,
        "metrics": metrics,
        "conditions": conditions,
        "expand": {
            p: ready and metrics[p]["correct"] == 20 and metrics[p]["wrong_investigations"] == 0
            for p in PATHS[:2]
        },
    }


def evaluate(info, calls):
    if info != metadata(info["model"]):
        raise ValueError("Manifest drift")
    jobs = schedule()
    if len(calls) != len(jobs):
        raise ValueError("Missing or extra observations")
    rows, main, inputs = [], {}, {}
    repeats = 0
    for n, (raw, job) in enumerate(zip(calls, jobs, strict=True), 1):
        row = check(raw, n, job, info["model"])
        key = job[:-1]
        if job[-1]:
            if raw["tokens"] != inputs[key]:
                raise ValueError("Cold input drift")
            repeats += row["result"] != "invalid" and row["answer"] == main[key]["answer"]
        else:
            main[key] = row
            inputs[key] = raw["tokens"]
        rows.append(row)
    results = files(main)
    return rows, results, dict(model=info["model"], **summarize(main, repeats, results))


def score(source, out):
    info = json.loads((source / "manifest.json").read_text())
    calls = [json.loads(line) for line in (source / "calls.jsonl").read_text().splitlines()]
    rows, results, summary = evaluate(info, calls)
    out.mkdir(parents=True)
    for name, values in (("calls", rows), ("files", results)):
        with (out / (name + ".csv")).open("x", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(values[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(values)
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    score(**vars(parser.parse_args()))
