"""Verify local experiment results across all baselines."""

import csv
from pathlib import Path

BASELINES = [
    "w10_full",
    "w10_none",
    "w10_rbac",
    "w10_ablation_no_pii",
    "w10_ablation_no_rbac",
    "w10_ablation_no_ttl",
    "w10_ablation_no_audit",
]


def main() -> None:
    for baseline in BASELINES:
        path = Path(f"runs/{baseline}/summary.csv")
        if not path.exists():
            print(f"{baseline:30} NOT FOUND")
            continue
        with path.open() as f:
            rows = list(csv.DictReader(f))
        passed = sum(1 for r in rows if r["compliance_pass"].lower() == "true")
        total = len(rows)
        name = baseline.replace("w10_", "")
        print(f"{name:25} {passed}/{total} ({100 * passed / total:.1f}%)")


if __name__ == "__main__":
    main()
