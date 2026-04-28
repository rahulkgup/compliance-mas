"""Upload per-scenario experiment results to Hugging Face."""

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


def load_results() -> list[dict]:
    records = []
    for baseline in BASELINES:
        path = Path(f"runs/{baseline}/summary.csv")
        if not path.exists():
            print(f"Skipping {baseline} — not found")
            continue
        with path.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                records.append(
                    {
                        "baseline": baseline.replace("w10_", ""),
                        "scenario_id": row["scenario_id"],
                        "name": row["name"],
                        "category": row["category"],
                        "domain": row["domain"],
                        "compliance_pass": row["compliance_pass"],
                        "num_operations": row["num_operations"],
                        "num_passed": row["num_passed"],
                        "num_failed": row["num_failed"],
                        "violations": row["violations"],
                    }
                )
    return records


def main() -> None:
    records = load_results()
    print(f"Loaded {len(records)} rows")

    for baseline in BASELINES:
        name = baseline.replace("w10_", "")
        rows = [r for r in records if r["baseline"] == name]
        passed = sum(1 for r in rows if r["compliance_pass"] == "true")
        print(f"  {name:25} {passed}/{len(rows)} ({100 * passed / len(rows):.1f}%)")

    dataset = Dataset.from_pandas(pd.DataFrame(records))
    HfApi().create_repo(repo_id=REPO_ID, repo_type="dataset", exist_ok=True)
    dataset.push_to_hub(REPO_ID, commit_message="Upload experiment results")
    print(f"Uploaded to https://huggingface.co/datasets/{REPO_ID}")


if __name__ == "__main__":
    main()
