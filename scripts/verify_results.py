import csv
from pathlib import Path

baselines = [
    "w10_full",
    "w10_none",
    "w10_rbac",
    "w10_ablation_no_pii",
    "w10_ablation_no_rbac",
    "w10_ablation_no_ttl",
    "w10_ablation_no_audit",
]

for b in baselines:
    with Path(f"runs/{b}/summary.csv").open() as f:
        rows = list(csv.DictReader(f))
    passed = sum(1 for r in rows if r["compliance_pass"].lower() == "true")
    total = len(rows)
    name = b.replace("w10_", "")
    print(f"{name:25} {passed}/{total} ({100 * passed / total:.1f}%)")
