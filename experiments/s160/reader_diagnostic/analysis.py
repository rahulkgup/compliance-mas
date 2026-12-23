"""C03 paired effects on action choice, stratified by prompt and edit."""

import argparse
import csv
import json
import random
from pathlib import Path
from statistics import mean

from .design import ARMS, SEED, WORLDS, require
from .verify import read, verify_stimuli


def interval(values):
    rng = random.Random(SEED)
    n = len(values)
    draws = sorted(sum(rng.choices(values, k=n)) / n for _ in range(5000))
    return [round(draws[ix], 6) for ix in (124, 4874)]


def by_case(rows):
    index = {(r["case"], r["arm"], r["world"]): r for r in rows if not r["cold"]}
    require(len(index) == 342 and len(rows) == 360, "Missing or duplicate observations")
    out = []
    for i in range(12):
        for arm in ARMS:
            family = arm if arm == "original" else arm[:-2]
            obs = [index[i, arm, w] for w in WORLDS]
            a, b, c = [r["ask"] for r in obs]
            item = {
                "case": i,
                "field": obs[0]["field"],
                "arm": arm,
                "family": family,
                "base_ask": a,
                "relevant_ask": b,
                "placebo_ask": c,
                "forward": int(a == 0 and b == 1),
                "reverse": int(a == 1 and b == 0),
                "always_ask": a * b,
                "always_work": (1 - a) * (1 - b),
                "evidence_delta": b - a,
                "evidence_flip": abs(b - a),
                "placebo_delta": c - a,
                "placebo_flip": abs(c - a),
                "net_relevance": b - c,
                "triple_correct": int((a, b, c) == (0, 1, 0)),
                "mean_accuracy": mean(r["correct"] for r in obs),
                "code0_share": mean(r["code0"] for r in obs),
                "margin_net": obs[1]["ask_margin"] - obs[2]["ask_margin"],
            }
            if family != "original":
                item["first_share"] = mean(r["first"] for r in obs)
                for name, j in [("mapping", 0), ("order", 1)]:
                    # Each undirected comparison appears at both endpoints. Orient
                    # every signed difference as bit=1 minus bit=0 before averaging.
                    bits = list(arm[-2:])
                    bits[j] = str(1 - int(bits[j]))
                    pair = family + "".join(bits)
                    diffs = [
                        (index[i, pair, w]["ask"] - r["ask"]) * (1 if bits[j] == "1" else -1)
                        for w, r in zip(WORLDS, obs, strict=True)
                    ]
                    item[name + "_flip"] = mean(abs(d) for d in diffs)
                    item[name + "_delta"] = mean(diffs)
            out.append(item)
    return out


def group(items, field="all", *, full=True):
    rows = [r for r in items if field == "all" or r["field"] == field]
    ids = sorted({r["case"] for r in rows})
    stats = {"cases": len(ids), "case_formats": len(rows)}
    for k in rows[0]:
        if k in ("case", "arm", "family", "field"):
            continue
        values = [mean(r[k] for r in rows if r["case"] == i) for i in ids]
        stats[k] = round(mean(values), 6)
        if full and k in (
            "evidence_delta",
            "placebo_delta",
            "placebo_flip",
            "net_relevance",
            "mapping_flip",
            "order_flip",
            "triple_correct",
            "margin_net",
        ):
            stats[k + "_ci"] = interval(values)
    return stats


def controls(rows):
    obs = {(r["case"], r["arm"], r["world"]): r for r in rows if not r["cold"]}
    results = {}
    for arm in ARMS:
        active = [obs[0, arm, v] for v in ("work", "ask")]
        repeats = [r for r in rows if r["cold"] and r["arm"] == arm]
        require(len(repeats) == 2, "Missing cold checks")
        results[arm] = {
            "active_correct": sum(r["correct"] for r in active),
            "active_work": active[0]["action"],
            "active_ask": active[1]["action"],
            "cold_changed": sum(
                r["choice"] != obs[r["case"], arm, r["world"]]["choice"] for r in repeats
            ),
            "cold_max_margin_change": round(
                max(
                    abs(r["ask_margin"] - obs[r["case"], arm, r["world"]]["ask_margin"])
                    for r in repeats
                ),
                6,
            ),
        }
    return results


def summarize(rows):
    cases = by_case(rows)
    families = {}
    for name in ("original", "neutral", "literal"):
        items = [r for r in cases if r["family"] == name]
        families[name] = group(items)
    return cases, {
        "families": families,
        "controls": controls(rows),
        "ties": sum(r["tied"] for r in rows),
        "evaluations": len(rows),
        "logical_tokens": sum(r["prompt_tokens"] for r in rows),
        "evaluated_tokens": sum(r["prompt_tokens"] - r["shared"] for r in rows),
    }


def write_csv(path, rows):
    with path.open("x", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)


def report(root, out):
    verify_stimuli()
    summaries = {}
    calls = []
    pairs = []
    cuts = []
    for model in ("qwen", "phi"):
        rows = read(root / model, model)
        cases, stats = summarize(rows)
        summaries[model] = stats
        calls.extend(rows)
        pairs.extend({"model": model, **c} for c in cases)
        for variable, values in (("arm", ARMS), ("family", ("original", "neutral", "literal"))):
            for value in values:
                items = [r for r in cases if r[variable] == value]
                for field in ("all", "weekday", "merchant"):
                    cuts.append(
                        {
                            "model": model,
                            "by": variable,
                            "name": value,
                            "field": field,
                            **group(items, field, full=False),
                        }
                    )
    out.mkdir(parents=True, exist_ok=False)
    write_csv(out / "calls.csv", calls)
    write_csv(out / "case_metrics.csv", pairs)
    write_csv(out / "breakdown.csv", cuts)
    (out / "summary.json").write_text(json.dumps(summaries, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("out", type=Path)
    report(**vars(parser.parse_args()))
