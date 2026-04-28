"""Fix schema mismatch in ComplianceMAS-Results dataset card."""

from huggingface_hub import HfApi

REPO_ID = "compliancemas/ComplianceMAS-Results"

CARD = """\
---
license: apache-2.0
tags:
- compliance
- benchmark
- multi-agent
- HIPAA
- GDPR
size_categories:
- n<10K
dataset_info:
  features:
  - name: baseline
    dtype: string
  - name: scenario_id
    dtype: string
  - name: name
    dtype: string
  - name: category
    dtype: string
  - name: domain
    dtype: string
  - name: compliance_pass
    dtype: string
  - name: num_operations
    dtype: string
  - name: num_passed
    dtype: string
  - name: num_failed
    dtype: string
  - name: violations
    dtype: string
---

# ComplianceMAS-Results

Per-scenario compliance results across 7 experimental configurations.

Companion to [ComplianceMAS-Bench](https://huggingface.co/datasets/compliancemas/ComplianceMAS-Bench).

## Configurations

| Baseline | Description | Pass Rate |
|----------|-------------|-----------|
| `full` | PII + RBAC + TTL + Audit | 42.4% |
| `none` | No middleware | 23.4% |
| `rbac` | RBAC only | 25.3% |
| `ablation_no_pii` | Full minus PII scanner | 42.4% |
| `ablation_no_rbac` | Full minus RBAC | 40.5% |
| `ablation_no_ttl` | Full minus TTL | 25.3% |
| `ablation_no_audit` | Full minus audit logger | 42.4% |
"""


def main() -> None:
    HfApi().upload_file(
        path_or_fileobj=CARD.encode("utf-8"),
        path_in_repo="README.md",
        repo_id=REPO_ID,
        repo_type="dataset",
        commit_message="Fix dataset card schema",
    )
    print(f"Uploaded to https://huggingface.co/datasets/{REPO_ID}")


if __name__ == "__main__":
    main()
