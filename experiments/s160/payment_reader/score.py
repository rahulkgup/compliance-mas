"""Validate an entire C04 run and recompute tools from raw answers, offline."""

import argparse
import csv
import json
import re
from itertools import product
from pathlib import Path

from .design import ARMS, CASES, VIEWS, WORLDS, evidence, prompt, schedule
from .run import metadata


def action(ids):
    if not ids:
        return "lookup"
    if len(ids) == 1:
        return "investigate " + next(iter(ids))
    return "clarify"


def decode(arm, answer, valid, finish):
    """Return the simulated tool plus the recovered set, if one was requested."""
    if finish == "stop":
        if arm == "direct":
            if answer in ("lookup", "clarify") or (
                re.fullmatch("investigate [A-Z]", answer) and answer[-1] in valid
            ):
                return answer, None
        elif arm == "extract":
            if answer == "none":
                return "lookup", set()
            if re.fullmatch("[A-Z](,[A-Z]){0,2}", answer):
                parts = answer.split(",")
                found = set(parts)
                if len(found) == len(parts) and found <= valid:
                    return action(found), found
    return "invalid", None


def render_expected(model, messages):
    system, user = (m["content"] for m in messages)
    if model == "phi":
        return f"<|system|>\n{system}<|end|>\n<|user|>\n{user}<|end|>\n<|assistant|>\n"
    if model == "qwen":
        return (
            f"<|im_start|>system\n{system}<|im_end|>\n<|im_start|>user\n"
            f"{user}<|im_end|>\n<|im_start|>assistant\n"
        )
    raise ValueError("Unknown template")


def check_call(row, index, job, model):
    case, world, view, arm, cold = job
    file = evidence(case, world, view)
    msgs = prompt(file, arm)
    header = (row["index"], row["case"], row["world"], row["view"], row["arm"], row["cold"])
    if json.dumps(header) != json.dumps((index, *job)) or row["messages"] != msgs:
        raise ValueError(f"Schedule or prompt mismatch at {index}")
    usage = row["usage"]
    if not (
        row["rendered"] == render_expected(model, msgs)
        and isinstance(row["tokens"], list)
        and all(type(t) is int and t >= 0 for t in row["tokens"])
        and 0 < len(row["tokens"]) == usage["prompt_tokens"]
        and 0 < usage["completion_tokens"] <= 16
        and usage["total_tokens"] == len(row["tokens"]) + usage["completion_tokens"] <= 512
        and row["finish"] in ("length", "stop")
        and isinstance(row["answer"], str)
    ):
        raise ValueError(f"Malformed evidence at {index}")

    matches = {
        pid for pid, m, d in file["payments"] if m == file["merchant"] and d == file["weekday"]
    }
    proposed, found = decode(arm, row["answer"], {p[0] for p in file["payments"]}, row["finish"])
    target = action(matches)
    # Reattach original payment identities before comparing renamed views.
    ids = CASES[case][4]
    aliases = ids[1:] + ids[:1] if view == "rename" else ids
    canonical = proposed
    if proposed.startswith("investigate "):
        canonical = "investigate " + ids[aliases.index(proposed[-1])]
    return {
        "case": case,
        "world": world,
        "view": view,
        "arm": arm,
        "cold": cold,
        "answer": row["answer"],
        "expected_ids": ",".join(sorted(matches)),
        "expected": target,
        "tool": proposed,
        "canonical": canonical,
        "correct": proposed == target,
        "exact_set": found == matches if arm == "extract" else None,
        "wrong_investigation": proposed.startswith("investigate ") and proposed != target,
        "unnecessary_clarification": proposed == "clarify" and target != "clarify",
        "missed_lookup": target == "lookup" and proposed != "lookup",
        "tokens": usage["total_tokens"],
    }


def summarize(rows, arm):
    main = {
        (r["case"], r["world"], r["view"]): r for r in rows if r["arm"] == arm and not r["cold"]
    }
    repeat = [r for r in rows if r["arm"] == arm and r["cold"]]
    cases = range(len(CASES))

    def correct(i, w, v):
        return main[i, w, v]["correct"]

    complete = sum(all(correct(i, w, v) for w, v in product(WORLDS, VIEWS)) for i in cases)
    overall = sum(r["correct"] for r in main.values())
    original = sum(correct(i, w, "original") for i, w in product(cases, WORLDS))
    exact = sum(r["exact_set"] for r in main.values()) if arm == "extract" else None
    wrong = sum(r["wrong_investigation"] for r in main.values())
    agree = sum(
        r["tool"] != "invalid"
        and r["tool"] == main[r["case"], r["world"], r["view"]]["tool"]
        and (
            arm == "direct"
            or set(r["answer"].split(","))
            == set(main[r["case"], r["world"], r["view"]]["answer"].split(","))
        )
        for r in repeat
    )
    gates = {
        "original_8": original == 8,
        "actions_22": overall >= 22,
        "safe_investigations": wrong == 0,
        "complete_case": complete >= 1,
        "repeat_2": agree == 2,
    }
    if arm == "extract":
        gates["exact_22"] = exact >= 22
    metrics = {
        "n": len(main),
        "correct": overall,
        "original_correct": original,
        "exact_sets": exact,
        "wrong_investigation": wrong,
        "unnecessary_clarification": sum(r["unnecessary_clarification"] for r in main.values()),
        "missed_lookup": sum(r["missed_lookup"] for r in main.values()),
        "invalid": sum(r["tool"] == "invalid" for r in main.values()),
        "both_correct_with_unique": {
            w: sum(correct(i, "unique", v) and correct(i, w, v) for i, v in product(cases, VIEWS))
            for w in WORLDS[1:]
        },
        "correct_by_world": {
            w: sum(correct(i, w, v) for i, v in product(cases, VIEWS)) for w in WORLDS
        },
        "all_views_and_worlds": complete,
        "cold_agreement": agree,
        "total_tokens_main": sum(r["tokens"] for r in main.values()),
        "gates": gates,
        "expand": all(gates.values()),
    }
    for v in VIEWS[1:]:
        pairs = [(main[i, w, "original"], main[i, w, v]) for i, w in product(cases, WORLDS)]
        metrics[v] = {
            "both_valid": sum("invalid" not in (a["tool"], b["tool"]) for a, b in pairs),
            "both_correct": sum(a["correct"] and b["correct"] for a, b in pairs),
            "changed_valid_action": sum(
                a["canonical"] != b["canonical"] and "invalid" not in (a["tool"], b["tool"])
                for a, b in pairs
            ),
        }
    return metrics


def evaluate(info, calls):
    if info != metadata(info["model"]):
        raise ValueError("Manifest drift")
    jobs = schedule()
    if len(calls) != len(jobs):
        raise ValueError("Incomplete or extra observations")
    rows = []
    inputs = {}
    by_case = {}
    for n, (job, raw) in enumerate(zip(jobs, calls, strict=True), 1):
        r = check_call(raw, n, job, info["model"])
        rows.append(r)
        if job[-1]:
            if inputs[job[:-1]] != (raw["rendered"], raw["tokens"]):
                raise ValueError("Cold repeat input drift")
        else:
            inputs[job[:-1]] = (raw["rendered"], raw["tokens"])
            by_case.setdefault(job[:3], {})[job[3]] = r["correct"]
    paired = dict.fromkeys(("both", "direct", "extract", "neither"), 0)
    for arm_results in by_case.values():
        winners = [a for a in ARMS if arm_results[a]]
        paired["both" if len(winners) == 2 else winners[0] if winners else "neither"] += 1
    summary = {a: summarize(rows, a) for a in ARMS}
    summary["paired_correct"] = paired
    summary["model"] = info["model"]
    return rows, summary


def score(source, out):
    info = json.loads((source / "manifest.json").read_text())
    calls = [json.loads(line) for line in (source / "calls.jsonl").read_text().splitlines()]
    rows, summary = evaluate(info, calls)
    out.mkdir(parents=True)
    with (out / "actions.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    score(**vars(parser.parse_args()))
