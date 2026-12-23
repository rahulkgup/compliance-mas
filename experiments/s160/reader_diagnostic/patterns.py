"""Exploratory, mutually exclusive patterns within each four-key evidence file."""

import argparse
import csv
from collections import Counter
from pathlib import Path

from .design import WORLDS, require


def classify(rows):
    require(
        len(rows) == 4 and len({r["arm"][-2:] for r in rows}) == 4,
        "Need a complete factorial block",
    )
    if len({r["action"] for r in rows}) == 1:
        return "always_" + rows[0]["action"]
    if len({r["choice"] for r in rows}) == 1:
        return "code_" + rows[0]["choice"]
    if len({int(r["first"]) for r in rows}) == 1:
        return "first_listed" if int(rows[0]["first"]) else "last_listed"
    return "mixed"


def write(source, out):
    with source.open() as f:
        rows = [r for r in csv.DictReader(f) if r["cold"] == "False" and r["world"] in WORLDS]
    counts = Counter()
    with out.open("x", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["model", "family", "case", "world", "pattern", "all_correct"])
        for model in ("qwen", "phi"):
            for family in ("neutral", "literal"):
                for case in range(12):
                    for world in WORLDS:
                        block = [
                            r
                            for r in rows
                            if r["model"] == model
                            and r["arm"].startswith(family)
                            and int(r["case"]) == case
                            and r["world"] == world
                        ]
                        pattern = classify(block)
                        writer.writerow(
                            [
                                model,
                                family,
                                case,
                                world,
                                pattern,
                                int(all(r["correct"] == "1" for r in block)),
                            ]
                        )
                        counts[model, family, pattern] += 1
    for group, n in sorted(counts.items()):
        print(*group, n)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    write(**vars(parser.parse_args()))
