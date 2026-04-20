"""Upload Croissant JSON-LD metadata file to ComplianceMAS-Bench."""

import json

from huggingface_hub import HfApi

REPO_ID = "compliancemas/ComplianceMAS-Bench"

METADATA = {
    "@context": "https://schema.org/",
    "@type": "Dataset",
    "name": "ComplianceMAS-Bench",
    "version": "1.0.0",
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
    "keywords": ["compliance", "HIPAA", "GDPR", "multi-agent", "benchmark", "synthetic"],
    "RAI:dataCollectionType": "Synthetic",
    "RAI:sensitiveContent": "Synthetic PII only — no real personal data",
    "RAI:intendedUse": "Benchmarking compliance middleware for multi-agent memory systems",
    "RAI:limitations": "Covers HIPAA and GDPR only; synthetic PII may not cover all real-world patterns",
}


def main() -> None:
    HfApi().upload_file(
        path_or_fileobj=json.dumps(METADATA, indent=2).encode("utf-8"),
        path_in_repo="croissant.json",
        repo_id=REPO_ID,
        repo_type="dataset",
        commit_message="Add Croissant JSON-LD metadata",
    )
    print(f"Uploaded to https://huggingface.co/datasets/{REPO_ID}")


if __name__ == "__main__":
    main()
