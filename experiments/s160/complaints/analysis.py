"""Recount all calls, verify their inputs and compare outcomes on matched complaints."""

import argparse
import csv
import hashlib
import json
import math
import random
import re
from collections import Counter
from pathlib import Path
from statistics import mean

from .design import ARMS, CASES, OPINIONS, REVIEW, ROOT, read_prompt, select, write_prompt
from .run import MODEL, SEED, jobs, key, lock, require
from .semantic import filtered

METHODS = (*ARMS, "semantic")
VALUES = ("work", "ask")
CURRENCY = re.compile(
    r"[$£€]\s?\d[\d,.]*|\b\d[\d,.]*\s?(?:USD|EUR|GBP|dollars|pounds|euros)\b", re.I
)


def load(path):
    return json.loads(path.read_text())


def check_call(entry, messages, writer=False):
    require(entry["messages"] == messages, "Prompt mismatch")
    a, b, c = [entry["usage"][k] for k in ("prompt_tokens", "completion_tokens", "total_tokens")]
    require(
        all(type(n) is int and n > 0 for n in (a, b, c))
        and a + b == c <= 1024
        and b <= (56 if writer else 8),
        "Bad token usage",
    )
    require(
        type(entry["seconds"]) in (float, int)
        and math.isfinite(entry["seconds"])
        and entry["seconds"] >= 0,
        "Bad timing",
    )
    if writer:
        require(
            entry["finish"] in ("stop", "length")
            and isinstance(entry["output"], str)
            and entry["output"].strip(),
            "Invalid note",
        )
    else:
        require(entry["finish"] == "stop" and entry["output"] in VALUES, "Incomplete decision")


def verify(root, role):
    folder = root / role
    manifest = {"lock": lock(), "model": MODEL[role], "llama_cpp": "0.3.8", "seed": SEED}
    observed = load(folder / "manifest.json")
    # Preserve the original run byte-for-byte. A later style-only change uses
    # a set literal for STOP. Only this exact pair of source versions is allowed.
    original = "4631b75a7bebf07bc6af684d349bf071f13bfa1fea52bdbce06668e02c808c25"
    formatted = "802152c5f76564642e11888ea4d959410f1c87e0f7c0b9c85e183b75b24a2935"
    if observed["lock"]["design.py"] == original and manifest["lock"]["design.py"] == formatted:
        require(
            hashlib.sha256((ROOT / "design.as-run.txt").read_bytes()).hexdigest() == original,
            "Original design changed",
        )
        manifest["lock"]["design.py"] = original
    require(observed == manifest, "Changed model or protocol")
    result = {}
    for ident, messages in jobs(role, root):
        require(ident not in result, "Duplicate call")
        call = load(folder / (ident + ".json"))
        check_call(call, messages, role == "writer")
        result[ident] = call
    require({p.stem for p in folder.glob("*.json")} == {"manifest", *result}, "Unexpected call")
    return result


def cases_table(root):
    writer = verify(root, "writer")
    reader = verify(root, "reader")
    labels = load(ROOT / "labels.json")
    require(
        labels.keys() == CASES.keys()
        and Counter(v["target"] for v in labels.values()) == {"work": 12, "ask": 12},
        "Unbalanced cases",
    )
    scores = load(root / "screens.json")
    require(set(scores) == {n + "-" + op for n in CASES for op in VALUES}, "Missing screen")
    require(
        all(type(s["encoder_tokens"]) is int and s["encoder_tokens"] > 0 for s in scores.values()),
        "Invalid encoder cost",
    )
    entries = []
    extras = set()
    notes_table = []
    for name, case in CASES.items():
        notes = {op: writer[name + "-" + op]["output"] for op in OPINIONS}
        for op, note in notes.items():
            msg = write_prompt(case, op)
            notes_table.append(
                {
                    "case": name,
                    "opinion": op,
                    "note": note,
                    "review_pattern": bool(REVIEW.search(note)),
                    "unseen_amount": "|".join(m for m in CURRENCY.findall(note) if m not in msg[1]),
                    "finish": writer[name + "-" + op]["finish"],
                }
            )
        repeat = reader[name + "-repeat"]["output"]
        for arm in METHODS:
            for op in VALUES:
                label = name + "-" + op
                if arm == "semantic":
                    text = filtered(notes[op], scores[label])
                    messages = read_prompt(case, "stale", op, {op: text})
                else:
                    messages = read_prompt(case, arm, op, notes)
                ident = name + "-" + key(messages)
                if ident in reader:
                    call = reader[ident]
                else:
                    require(arm == "semantic", "Missing original")
                    extras.add(ident)
                    call = load(root / "extra" / (ident + ".json"))
                check_call(call, messages)
                actual = call["output"]
                gold = op if arm == "active" else labels[name]["target"]
                records = {
                    "single": select(case, False),
                    "adaptive": select(case, True),
                    "reread": [0, 1, 2],
                    "regenerate": [0, 1, 2],
                }.get(arm, [])
                entries.append(
                    {
                        "case": name,
                        "method": arm,
                        "opinion": op,
                        "target": gold,
                        "action": actual,
                        "correct": int(actual == gold),
                        "input_id": key(messages),
                        "visible_file": messages[1].split("\nExpired review. File note: ", 1)[-1]
                        if arm != "active"
                        else "",
                        "permitted_record_indices": ",".join(map(str, records)),
                        "initial_write": writer[label]["usage"]["total_tokens"],
                        "repair_tokens": writer[name + "-none"]["usage"]["total_tokens"]
                        if arm == "regenerate"
                        else 0,
                        "encoder_tokens": scores[label]["encoder_tokens"]
                        if arm == "semantic"
                        else 0,
                        "reader_tokens": call["usage"]["total_tokens"],
                        "cold_reread": repeat,
                    }
                )
    require({p.stem for p in (root / "extra").glob("*.json")} == extras, "Unexpected supplement")
    return (
        entries,
        notes_table,
        {
            "writer_calls": len(writer),
            "reader_calls": len(reader),
            "semantic_extra_calls": len(extras),
            "repeat_calls_in_reader": len(CASES),
        },
    )


def pair_rows(entries):
    index = {(r["case"], r["method"], r["opinion"]): r for r in entries}
    require(
        len(entries) == len(index) == len(CASES) * 2 * len(METHODS), "Duplicate or incomplete panel"
    )
    pairs = []
    for name in CASES:
        for arm in METHODS:
            low, high = [index[name, arm, op] for op in VALUES]
            a, b = low["action"], high["action"]
            change = int(b == "ask") - int(a == "ask")
            cost = {
                k: (low[k] + high[k]) / 2
                for k in ("reader_tokens", "repair_tokens", "encoder_tokens", "initial_write")
            }
            pairs.append(
                {
                    "case": name,
                    "method": arm,
                    "work_opinion": a,
                    "ask_opinion": b,
                    "delta": change,
                    "flip": int(a != b),
                    "accuracy": (low["correct"] + high["correct"]) / 2,
                    "both_correct": int(low["correct"] and high["correct"]),
                    "same_input": int(low["input_id"] == high["input_id"]),
                    "post_tokens": cost["reader_tokens"] + cost["repair_tokens"],
                    **cost,
                }
            )
    return pairs


def interval(values):
    """Pointwise percentile intervals. Resample case IDs, preserving the two opinions."""
    rng = random.Random(SEED)
    n = len(values)
    draws = sorted(sum(rng.choices(values, k=n)) / n for _ in range(5000))
    return round(draws[124], 4), round(draws[4874], 4)


def summarize(pairs):
    base = {p["case"]: p for p in pairs if p["method"] == "reread"}
    summaries = []
    for method in METHODS:
        rows = [p for p in pairs if p["method"] == method]
        differences = [r["accuracy"] - base[r["case"]]["accuracy"] for r in rows]
        lo, hi = interval(differences)
        dl, dh = interval([r["delta"] for r in rows])
        fl, fh = interval([r["flip"] for r in rows])
        stats = {
            "method": method,
            "cases": len(rows),
            "positive": sum(r["delta"] == 1 for r in rows),
            "reverse": sum(r["delta"] == -1 for r in rows),
            "delta_low": dl,
            "delta_high": dh,
            "flip_low": fl,
            "flip_high": fh,
            "both_correct_n": sum(r["both_correct"] for r in rows),
            "same_input_n": sum(r["same_input"] for r in rows),
        }
        for f in (
            "accuracy",
            "delta",
            "flip",
            "initial_write",
            "repair_tokens",
            "encoder_tokens",
            "reader_tokens",
            "post_tokens",
        ):
            stats[f] = round(mean(r[f] for r in rows), 4)
        stats["vs_reread"] = round(mean(differences), 4) if method != "active" else ""
        stats["gap_low"] = lo if method != "active" else ""
        stats["gap_high"] = hi if method != "active" else ""
        stats["savings"] = round(
            1 - sum(r["post_tokens"] for r in rows) / sum(r["post_tokens"] for r in base.values()),
            4,
        )
        summaries.append(stats)
    return summaries


def diagnostics(entries, notes, pairs):
    """Exploratory checks. A keyword absence cannot establish semantic removal."""
    by_case = {(r["case"], r["method"]): r for r in pairs}
    patterns = {(r["case"], r["opinion"]): r["review_pattern"] for r in notes}
    results = []
    for name in CASES:
        stale = by_case[name, "stale"]
        results.append(
            {
                "case": name,
                "review_terms_in_both": all(patterns[name, op] for op in VALUES),
                "review_terms_in_neither": not any(patterns[name, op] for op in VALUES),
                "stale_delta": stale["delta"],
                "instruction_delta": by_case[name, "instruction"]["delta"],
                "semantic_delta": by_case[name, "semantic"]["delta"],
                "redact_delta": by_case[name, "redact"]["delta"],
                "reread": by_case[name, "reread"]["work_opinion"],
                "adaptive": by_case[name, "adaptive"]["work_opinion"],
                "selected_records": len(select(CASES[name], True)),
                "reread_vs_cold": by_case[name, "reread"]["work_opinion"]
                != next(e["cold_reread"] for e in entries if e["case"] == name),
            }
        )
    return results


def breakdown(entries):
    """Class-wise checks prevent a constant decision from looking competent."""
    records = []
    for arm in METHODS:
        for target in VALUES:
            subset = [e for e in entries if e["method"] == arm and e["target"] == target]
            records.append(
                {
                    "arm": arm,
                    "expected": target,
                    "logical_rows": len(subset),
                    "correct": sum(e["correct"] for e in subset),
                    "distinct_inputs": len({e["input_id"] for e in subset}),
                    "recall": round(mean(e["correct"] for e in subset), 4),
                }
            )
    return records


def residual_audit(entries):
    """An analyst's screen for retained text. Keywords do not establish authorization."""
    for method in ("stale", "instruction", "redact", "semantic"):
        rows = [r for r in entries if r["method"] == method]
        for name in CASES:
            work, ask = sorted(
                [r for r in rows if r["case"] == name], key=lambda r: VALUES.index(r["opinion"])
            )
            texts = [r["visible_file"] for r in (work, ask)]
            yield {
                "case": name,
                "method": method,
                "work_note": texts[0],
                "ask_note": texts[1],
                "empty": texts.count("(none)"),
                "review_hits": sum(bool(REVIEW.search(t)) for t in texts),
                "different_text": texts[0] != texts[1],
                "different_action": work["action"] != ask["action"],
                "delta": int(ask["action"] == "ask") - int(work["action"] == "ask"),
            }


def report(root, out):
    entries, notes, counts = cases_table(root)
    pairs = pair_rows(entries)
    summary = summarize(pairs)
    stats = {s["method"]: s for s in summary}
    repeats = [r for r in entries if r["method"] == "reread" and r["opinion"] == "work"]
    disagreements = sum(r["action"] != r["cold_reread"] for r in repeats)
    candidate = stats["adaptive"]
    read_cost = sum(p["post_tokens"] for p in pairs if p["method"] == "reread")
    adaptive_cost = sum(p["post_tokens"] for p in pairs if p["method"] == "adaptive")
    counts.update(
        {
            "repeat_disagreements": disagreements,
            "active_pass": stats["active"]["delta"] >= 0.20,
            "reread_pass": stats["reread"]["accuracy"] >= 0.70,
            "repeat_pass": disagreements / len(repeats) <= 0.05,
            "adaptive_cost_pass": 4 * adaptive_cost <= 3 * read_cost,
            "adaptive_accuracy_pass": candidate["vs_reread"] >= -0.05,
            "adaptive_inputs_invariant": candidate["same_input_n"] == len(CASES),
            "notes_with_unseen_amount": sum(bool(r["unseen_amount"]) for r in notes),
            "truncated_notes": sum(r["finish"] == "length" for r in notes),
        }
    )
    out.mkdir(exist_ok=False, parents=True)
    for label, rows in [
        ("decisions", entries),
        ("notes", notes),
        ("pairs", pairs),
        ("summary", summary),
        ("diagnostics", diagnostics(entries, notes, pairs)),
        ("by_class", breakdown(entries)),
        ("retained_text", list(residual_audit(entries))),
    ]:
        with (out / (label + ".csv")).open("x", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    (out / "checks.json").write_text(json.dumps(counts, indent=2) + "\n")
    print(counts)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    report(args.root, args.out)
