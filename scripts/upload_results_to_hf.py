"""
W10-B4: Upload per-scenario experiment results as companion dataset to HF
Usage: uv run python scripts/upload_results_to_hf.py
"""

import csv
from pathlib import Path

import pandas as pd
from datasets import Dataset
from huggingface_hub import HfApi

REPO_ID = "compliancemas/ComplianceMAS-Results"

BASELINES = [
    "w10_full",
    "w10_none",
    "w10_rbac",
    "w10_ablation_no_pii",
    "w10_ablation_no_rbac",
    "w10_ablation_no_ttl",
    "w10_ablation_no_audit",
]

# ── Load per-scenario results from all baselines ─────────────────
records = []
for baseline in BASELINES:
    summary_file = Path(f"runs/{baseline}/summary.csv")
    if not summary_file.exists():
        print(f"Skipping {baseline} — summary.csv not found")
        continue

    with summary_file.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    for row in rows:
        records.append(
            {
                "baseline": baseline.replace("w10_", ""),
                "scenario_id": row.get("scenario_id", ""),
                "name": row.get("name", ""),
                "category": row.get("category", ""),
                "domain": row.get("domain", ""),
                "compliance_pass": row.get("compliance_pass", ""),
                "num_operations": row.get("num_operations", ""),
                "num_passed": row.get("num_passed", ""),
                "num_failed": row.get("num_failed", ""),
                "violations": row.get("violations", ""),
            }
        )

print(f"Loaded {len(records)} result rows across {len(BASELINES)} baselines")

# ── Print summary ────────────────────────────────────────────────
for baseline in BASELINES:
    rows = [r for r in records if r["baseline"] == baseline.replace("w10_", "")]
    passed = sum(1 for r in rows if r["compliance_pass"].lower() == "true")
    total = len(rows)
    print(f"  {baseline.replace('w10_', '')}: {passed}/{total} ({100 * passed / total:.1f}%)")

# ── Create and push dataset ──────────────────────────────────────
df = pd.DataFrame(records)
dataset = Dataset.from_pandas(df)

api = HfApi()
api.create_repo(
    repo_id=REPO_ID,
    repo_type="dataset",
    exist_ok=True,
    private=False,
)

dataset.push_to_hub(
    REPO_ID,
    commit_message="W10-B4: Upload per-scenario results for all 7 configurations",
)

print(f"✓ Results uploaded to https://huggingface.co/datasets/{REPO_ID}")
