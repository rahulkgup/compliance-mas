"""Recount trials and complete workflows without exposing the trial texts or answer keys."""

import csv
import sys
from collections import Counter
from pathlib import Path

from analyze import grouped
from verify import NATIVE, SYSTEMS, check, compare

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
MODELS = ("phi", "qwen")
GATES = ("g1", "g2", "g3", "g4", "first_pass")


def read(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def distributions(trials):
    """Count workflows passing k of their four trials. Discard workflow identities."""
    for (model, system), rows in sorted(grouped(trials, "model", "system").items()):
        workflows = grouped(rows, "case")
        check(len(workflows) == 6 and all(len(v) == 4 for v in workflows.values()), "design")
        for key in GATES:
            bins = Counter(sum(int(x[key]) for x in group) for group in workflows.values())
            yield {
                "model": model,
                "system": system,
                "gate": key,
                **{f"passed_{i}": bins[i] for i in range(5)},
            }


def audit():
    rows = read(RESULTS / "workflow_counts.csv")
    totals = read(RESULTS / "cumulative.csv")
    check(len(rows) == len(MODELS) * len(SYSTEMS) * len(GATES), "histogram coverage")
    for m in MODELS:
        for group in (*SYSTEMS, "native"):
            names = NATIVE if group == "native" else (group,)
            for gate in GATES:
                cells = [
                    r
                    for r in rows
                    if r["model"] == m and r["gate"] == gate and r["system"] in names
                ]
                check(sorted(r["system"] for r in cells) == sorted(names), "system coverage")
                trials = complete = 0
                for r in cells:
                    counts = [int(r[f"passed_{i}"]) for i in range(5)]
                    check(min(counts) >= 0 and sum(counts) == 6, "workflow count")
                    trials += sum(i * n for i, n in enumerate(counts))
                    complete += counts[4]
                for suffix, n, score in (("", 24, trials), ("_pairs", 6, complete)):
                    (entry,) = [
                        r for r in totals if r["model"] == m and r["group"] == group + suffix
                    ]
                    check(
                        int(entry["total"]) == n * len(names) and int(entry[gate]) == score,
                        (m, group, gate, suffix),
                    )
        trial, pair = [
            next(r for r in totals if r["model"] == m and r["group"] == g)
            for g in ("native", "native_pairs")
        ]
        print(
            m,
            "cumulative passes per trial",
            *[trial[k] for k in GATES[:-1]],
            "and per workflow/store",
            *[pair[k] for k in GATES[:-1]],
        )


if __name__ == "__main__":
    audit()
    if len(sys.argv) == 2:
        # With the full evidence archive, additionally check the aggregate exports.
        folder = Path(sys.argv[1])
        hist = list(distributions(read(folder / "trials_and_controls.csv")))
        compare(RESULTS / "workflow_counts.csv", hist, "model", "system", "gate")
        for f in ("controlled_counts.csv", "details.csv", "cumulative.csv"):
            check(read(RESULTS / f) == read(folder / f), f)
        print("Matched all aggregate exports to the complete analysis.")
    elif len(sys.argv) != 1:
        raise SystemExit("Usage: python check_results.py [analysis_directory]")
