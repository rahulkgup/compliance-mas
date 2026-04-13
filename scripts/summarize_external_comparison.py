#!/usr/bin/env python3
"""Build comparative failure distribution artifacts from experiment results."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path


def _load_results(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarize comparative failure distributions.")
    parser.add_argument(
        "run_dirs",
        nargs="+",
        type=Path,
        help="Run directories containing results.json files.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("runs/w8_comparative"),
        help="Directory where comparative artifacts should be written.",
    )
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    counts: Counter[tuple[str, str, str, str, str]] = Counter()
    summaries: list[dict[str, object]] = []

    for run_dir in args.run_dirs:
        payload = _load_results(run_dir / "results.json")
        system = str(payload["baseline"])
        summaries.append(
            {
                "system": system,
                "run_dir": str(run_dir),
                "total_scenarios": payload["total_scenarios"],
                "passed": payload["passed"],
                "failed": payload["failed"],
            }
        )
        for scenario in payload["scenarios"]:
            category = str(scenario["category"])
            for operation in scenario["operation_results"]:
                if operation["match"]:
                    continue
                counts[
                    (
                        system,
                        category,
                        str(operation["operation"]),
                        str(operation["expected"]),
                        str(operation["actual"]),
                    )
                ] += 1

    with (args.out_dir / "failure_distribution.csv").open(
        "w", encoding="utf-8", newline=""
    ) as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["system", "category", "operation", "expected", "actual", "count"],
        )
        writer.writeheader()
        for (system, category, operation, expected, actual), count in sorted(counts.items()):
            writer.writerow(
                {
                    "system": system,
                    "category": category,
                    "operation": operation,
                    "expected": expected,
                    "actual": actual,
                    "count": count,
                }
            )

    with (args.out_dir / "system_summary.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["system", "run_dir", "total_scenarios", "passed", "failed"],
        )
        writer.writeheader()
        writer.writerows(summaries)


if __name__ == "__main__":
    main()
