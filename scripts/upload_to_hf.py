"""
W10-B1 + W10-B2: Create and upload ComplianceMAS-Bench to Hugging Face
Usage: uv run python scripts/upload_to_hf.py
"""

import json
from pathlib import Path

import pandas as pd
from datasets import Dataset
from huggingface_hub import HfApi

# ── Config ───────────────────────────────────────────────────────
HF_REPO_ID = "compliancemas/ComplianceMAS-Bench"
SCENARIOS_DIR = Path("bench/scenarios")

# ── Load all scenarios ───────────────────────────────────────────
records = []
for json_file in sorted(SCENARIOS_DIR.rglob("*.json")):
    with json_file.open(encoding="utf-8") as f:
        scenario = json.load(f)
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

print(f"Loaded {len(records)} scenarios")

# ── Create HF dataset ────────────────────────────────────────────
df = pd.DataFrame(records)
dataset = Dataset.from_pandas(df)

# ── Create repo and push ─────────────────────────────────────────
api = HfApi()
api.create_repo(
    repo_id=HF_REPO_ID,
    repo_type="dataset",
    exist_ok=True,
    private=False,
)

dataset.push_to_hub(
    HF_REPO_ID,
    commit_message="W10-B2: Upload 269 ComplianceMAS-Bench scenarios",
)

print(f"✓ Dataset uploaded to https://huggingface.co/datasets/{HF_REPO_ID}")
