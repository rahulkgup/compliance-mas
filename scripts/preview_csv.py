import csv
from pathlib import Path

with Path("docs/stratified_review_30.csv").open(encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

print(f"Total rows: {len(rows)}\n")
print(f"{'ID':<8} {'Domain':<14} {'Failure Mode':<30} {'Adv':<5} Name")
print("-" * 100)
for r in rows:
    print(
        f"{r['scenario_id']:<8} {r['domain']:<14} {r['failure_mode']:<30} {r['adversarial']:<5} {r['name'][:45]}"
    )
