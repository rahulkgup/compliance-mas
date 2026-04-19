"""
W10-B3 fix: Upload formal Croissant JSON-LD metadata file
"""

import json

from huggingface_hub import HfApi

REPO_ID = "compliancemas/ComplianceMAS-Bench"

croissant = {
    "@context": "https://schema.org/",
    "@type": "Dataset",
    "name": "ComplianceMAS-Bench",
    "version": "1.0.0",
    "description": "The first systematic benchmark for evaluating compliance behaviour in multi-agent memory systems.",
    "license": "https://opensource.org/licenses/Apache-2.0",
    "url": "https://huggingface.co/datasets/compliancemas/ComplianceMAS-Bench",
    "creator": [
        {"@type": "Person", "name": "Gowtham Siddegowda"},
        {"@type": "Person", "name": "Rahul Gupta"},
        {"@type": "Person", "name": "Harrish"},
        {"@type": "Person", "name": "Nimitha"},
        {"@type": "Person", "name": "Jagannatha"},
        {"@type": "Person", "name": "Nivas"},
    ],
    "keywords": [
        "compliance",
        "HIPAA",
        "GDPR",
        "multi-agent",
        "benchmark",
        "synthetic",
        "PII",
        "privacy",
    ],
    "RAI:dataCollectionType": "Synthetic",
    "RAI:sensitiveContent": "Synthetic PII only — no real personal data",
    "RAI:intendedUse": "Benchmarking compliance middleware for multi-agent memory systems",
    "RAI:limitations": "Covers HIPAA and GDPR only; synthetic PII may not cover all real-world patterns",
    "RAI:biasConsiderations": "Healthcare domain over-represented; ground truth based on team consensus",
    "distribution": [
        {
            "@type": "DataDownload",
            "encodingFormat": "application/x-parquet",
            "contentUrl": "https://huggingface.co/datasets/compliancemas/ComplianceMAS-Bench/resolve/main/data/train-00000-of-00001.parquet",
        }
    ],
    "recordSet": [
        {
            "@type": "RecordSet",
            "name": "scenarios",
            "description": "Compliance benchmark scenarios",
            "field": [
                {"@type": "Field", "name": "scenario_id", "dataType": "Text"},
                {"@type": "Field", "name": "name", "dataType": "Text"},
                {"@type": "Field", "name": "description", "dataType": "Text"},
                {"@type": "Field", "name": "category", "dataType": "Text"},
                {"@type": "Field", "name": "domain", "dataType": "Text"},
                {"@type": "Field", "name": "regulations", "dataType": "Text"},
                {"@type": "Field", "name": "failure_mode", "dataType": "Text"},
                {"@type": "Field", "name": "agents", "dataType": "Text"},
                {"@type": "Field", "name": "operations", "dataType": "Text"},
                {"@type": "Field", "name": "expected_outcome", "dataType": "Text"},
            ],
        }
    ],
}

api = HfApi()
api.upload_file(
    path_or_fileobj=json.dumps(croissant, indent=2).encode("utf-8"),
    path_in_repo="croissant.json",
    repo_id=REPO_ID,
    repo_type="dataset",
    commit_message="W10-B3: Add formal Croissant JSON-LD metadata file (Action 8)",
)
print(f"✓ Croissant metadata uploaded to https://huggingface.co/datasets/{REPO_ID}")
