"""Recount raw decisions independently, visiting each mapping/order edge once."""

import argparse
import json
from collections import Counter
from itertools import product
from pathlib import Path


def check(test, message):
    if not test:
        raise ValueError(message)


def recount(folder, summary):
    calls = {}
    replays = {}
    for file in sorted((folder / "calls").glob("*.json")):
        rec = json.loads(file.read_text())
        arm = rec["arm"]
        family = "original" if arm == "original" else arm[:-2]
        m, o = (0, 0) if family == "original" else map(int, arm[-2:])
        codes = ["A", "B"] if family == "neutral" else ["work", "ask"]
        token = int(rec["scores"][codes[1]] > rec["scores"][codes[0]])
        check(rec["chosen"] == codes[token], "Wrong argmax")
        action = token ^ m
        key = (family, rec["case"], rec["world"], m, o)
        block = replays if rec["cold"] else calls
        check(key not in block, "Duplicate cell")
        block[key] = action
    check(len(calls) == 342 and len(replays) == 18, "Wrong call counts")
    result = {}
    for family in ("neutral", "literal", "original"):
        bits = [0] if family == "original" else [0, 1]
        counts = Counter(forward=0, reverse=0, always_work=0, always_ask=0)
        n = 12 * len(bits) ** 2
        for i, m, o in product(range(12), bits, bits):
            base, relevant, placebo = [
                calls[family, i, v, m, o] for v in ("base", "relevant", "placebo")
            ]
            counts[("always_work", "forward", "reverse", "always_ask")[2 * base + relevant]] += 1
            counts["placebo_flip"] += base != placebo
            counts["placebo_delta"] += placebo - base
            counts["triple_correct"] += (base, relevant, placebo) == (0, 1, 0)
            counts["net_relevance"] += relevant - placebo
            counts["evidence_delta"] += relevant - base
            counts["evidence_flip"] += relevant != base
        stats = summary["families"][family]
        for k in (
            "always_work",
            "forward",
            "reverse",
            "always_ask",
            "placebo_flip",
            "placebo_delta",
            "net_relevance",
            "evidence_delta",
            "evidence_flip",
            "triple_correct",
        ):
            check(round(counts[k] / n, 6) == stats[k], k)
        counts["case_formats"] = n
        controls = Counter()
        for m, o in product(bits, bits):
            name = family if family == "original" else family + str(m) + str(o)
            right = (1 - calls[family, 0, "work", m, o]) + calls[family, 0, "ask", m, o]
            changes = sum(
                v != calls[k] for k, v in replays.items() if k[0] == family and k[3:] == (m, o)
            )
            check(
                right == summary["controls"][name]["active_correct"]
                and changes == summary["controls"][name]["cold_changed"],
                "Control score mismatch",
            )
            controls.update({"correct": right, "n": 2, "repeat_changes": changes})
        result[family] = {"evidence": dict(counts), "controls": dict(controls)}
        if family == "original":
            continue
        for kind, items in (
            ("evidence", list(product(range(12), ("base", "relevant", "placebo")))),
            ("controls", [(0, "work"), (0, "ask")]),
        ):
            for axis in ("mapping", "order"):
                pairs = []
                for (case, w), fixed in product(items, bits):
                    a, b = [
                        calls[family, case, w, change, fixed]
                        if axis == "mapping"
                        else calls[family, case, w, fixed, change]
                        for change in bits
                    ]
                    pairs.append(b - a)
                result[family][kind][axis] = {
                    "forward": pairs.count(1),
                    "reverse": pairs.count(-1),
                    "flips": sum(map(abs, pairs)),
                    "n": len(pairs),
                }
                if kind == "evidence":
                    check(
                        round(sum(map(abs, pairs)) / len(pairs), 6) == stats[axis + "_flip"],
                        "Gross effect",
                    )
                    check(
                        round(sum(pairs) / len(pairs), 6) == stats[axis + "_delta"], "Signed effect"
                    )
        choices = [
            (a ^ m, a ^ o)
            for (f, i, w, m, o), a in calls.items()
            if f == family and w in ("base", "relevant", "placebo")
        ]
        zero = sum(token == 0 for token, _ in choices)
        first = sum(pos == 0 for _, pos in choices)
        check(
            stats["code0_share"] == round(zero / len(choices), 6)
            and stats["first_share"] == round(first / len(choices), 6),
            "Choice shares",
        )
        counts = result[family]["evidence"]
        counts.update({"first_code": zero, "first_listed": first, "decisions": len(choices)})
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("summary", type=Path)
    args = parser.parse_args()
    summary = json.loads(args.summary.read_text())
    print(
        json.dumps(
            {model: recount(args.root / model, summary[model]) for model in ("qwen", "phi")},
            indent=2,
        )
    )
