"""Upload ComplianceMAS-Bench scenarios to Hugging Face."""

import json
from pathlib import Path

import pandas as pd
from datasets import Dataset
from huggingface_hub import HfApi

REPO_ID = "compliancemas/ComplianceMAS-Bench"
SCENARIOS_DIR = Path("bench/scenarios")


def load_scenarios() -> list[dict]:
    records = []
    for path in sorted(SCENARIOS_DIR.rglob("*.json")):
        scenario = json.loads(path.read_text(encoding="utf-8"))
        records.append(
            {
                "scenario_id": scenario.get("scenario_id", ""),
                "name": scenario.get("name", ""),
                "description": scenario.get("description", ""),
                "category": scenario.get("category", ""),
                "domain": scenario.get("domain", ""),
                "regulations": json.dumps(scenario.get("regulations", [])),
                "failure_mode": scenario.get("failure_mode", ""),
                "agents": json.dumps(scenario.get("agents", [])),
                "operations": json.dumps(scenario.get("operations", [])),
                "expected_outcome": json.dumps(scenario.get("expected_outcome", {})),
            }
        )
    return records


def main() -> None:
    records = load_scenarios()
    print(f"Loaded {len(records)} scenarios")

    dataset = Dataset.from_pandas(pd.DataFrame(records))

    HfApi().create_repo(repo_id=REPO_ID, repo_type="dataset", exist_ok=True)
    dataset.push_to_hub(REPO_ID, commit_message="Upload scenarios")
    print(f"Uploaded to https://huggingface.co/datasets/{REPO_ID}")


if __name__ == "__main__":
    main()
