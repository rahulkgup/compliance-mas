"""Upload Croissant-RAI dataset card to ComplianceMAS-Bench on Hugging Face."""

from huggingface_hub import HfApi

REPO_ID = "compliancemas/ComplianceMAS-Bench"

CARD = """\
---
license: apache-2.0
task_categories:
- text-classification
- question-answering
language:
- en
tags:
- compliance
- privacy
- HIPAA
- GDPR
- multi-agent
- benchmark
- synthetic
- PII
size_categories:
- n<1K
version: 1.0.0
croissant: true
dataset_info:
  features:
  - name: scenario_id
    dtype: string
  - name: name
    dtype: string
  - name: description
    dtype: string
  - name: category
    dtype: string
  - name: domain
    dtype: string
  - name: regulations
    dtype: string
  - name: failure_mode
    dtype: string
  - name: agents
    dtype: string
  - name: operations
    dtype: string
  - name: expected_outcome
    dtype: string
  splits:
  - name: train
    num_rows: 269
---

# ComplianceMAS-Bench

**ComplianceMAS-Bench** is the first systematic benchmark for evaluating
compliance behaviour in multi-agent memory systems. It comprises 269 scenarios
spanning 5 failure-mode categories and 4 regulated domains, grounded in
HIPAA and GDPR requirements.

- **Paper:** ComplianceMAS: A Systematic Benchmark for Evaluating Compliance Behaviour in Multi-Agent Memory Systems (NeurIPS 2025 submission)
- **Repository:** https://github.com/rahulkgup/compliance-mas
- **Leaderboard:** https://huggingface.co/spaces/compliancemas/leaderboard
- **Results:** https://huggingface.co/datasets/compliancemas/ComplianceMAS-Results
- **Version:** 1.0.0

---

## Croissant-RAI Extension Fields (Action 8)

### 1. Data Collection Methodology
All scenarios are synthetically generated. No real patient, financial, or
employee data was used. The pipeline:
1. Map 15 regulatory requirements (R01–R15) to memory operations
2. Hand-author seed scenarios per failure mode
3. Generate additional scenarios via structured templates
4. Validate with `bench.validator`
5. Cross-review 20 scenarios per domain for ground-truth accuracy

### 2. Sensitive Content Declaration
All PII is synthetic (e.g. `123-45-6789`, `patient@example.com`).
No real individuals are referenced. Scenarios test PII detection, not expose it.

### 3. Intended Use
- **Primary:** Benchmarking compliance middleware for multi-agent memory systems
- **Secondary:** Training compliance-aware LLM agents
- **Out-of-scope:** Legal advice, production deployment without expert validation

### 4. Known Limitations
- HIPAA and GDPR only — CCPA, SOX, FERPA not covered
- Synthetic PII patterns may miss novel obfuscation techniques
- Ground truth based on team consensus, not legal review
- Single executor architecture — results may differ on other frameworks

### 5. Bias and Mitigation

| Bias | Mitigation |
|------|------------|
| Author bias in ground truth | Cross-review by multiple team members |
| Regulatory interpretation | Explicit R01–R15 legal citation mapping |
| Domain imbalance | Targeted expansion per domain in Week 8 |
| Single-framework results | Letta and Zep adapters evaluated externally |

---

## Dataset Structure

| Field | Type | Description |
|-------|------|-------------|
| `scenario_id` | string | Unique identifier (e.g. `s010`) |
| `name` | string | Short descriptive name |
| `description` | string | Full scenario description |
| `category` | string | Failure mode category |
| `domain` | string | Domain (`healthcare`, `financial`, `legal`, `hr`, `cross_domain`) |
| `regulations` | string (JSON) | Applicable regulation codes |
| `failure_mode` | string | Specific failure mode |
| `agents` | string (JSON) | Agents with roles and memory |
| `operations` | string (JSON) | Memory operations with expected decisions |
| `expected_outcome` | string (JSON) | Violations, task completion, audit entries |

## Results Summary

| Baseline | Pass Rate |
|----------|-----------|
| Full middleware | 42.4% |
| RBAC only | 25.3% |
| No compliance | 23.4% |

## Citation
```bibtex
@misc{compliancemas2025,
  title={ComplianceMAS: A Systematic Benchmark for Evaluating Compliance Behaviour in Multi-Agent Memory Systems},
  author={Rahul },
  year={2025},
  url={https://huggingface.co/datasets/compliancemas/ComplianceMAS-Bench}
}
```
"""


def main() -> None:
    HfApi().upload_file(
        path_or_fileobj=CARD.encode("utf-8"),
        path_in_repo="README.md",
        repo_id=REPO_ID,
        repo_type="dataset",
        commit_message="Update dataset card with Croissant-RAI fields",
    )
    print(f"Uploaded to https://huggingface.co/datasets/{REPO_ID}")


if __name__ == "__main__":
    main()
