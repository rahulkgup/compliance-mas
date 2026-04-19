"""
W10-B3: Populate Croissant-RAI extension fields thoroughly (Action 8)
Usage: uv run python scripts/create_dataset_card.py
"""

from huggingface_hub import HfApi

REPO_ID = "compliancemas/ComplianceMAS-Bench"

CARD = """---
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
creators:
- name: Gowtham Siddegowda
  role: CI & Test Infrastructure Lead
- name: Harrish
  role: PII & Paper Sections
- name: Nimitha
  role: Scenario Expansion
- name: Jagannatha
  role: Audit & Paper Sections
- name: Nivas
  role: Execution Engine
- name: Rahul Gupta
  role: Project Lead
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

[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)
[![Scenarios](https://img.shields.io/badge/Scenarios-269-green)](https://huggingface.co/datasets/compliancemas/ComplianceMAS-Bench)
[![Domains](https://img.shields.io/badge/Domains-5-orange)](https://huggingface.co/datasets/compliancemas/ComplianceMAS-Bench)

## Dataset Description

**ComplianceMAS-Bench** is the first systematic benchmark for evaluating
compliance behaviour in multi-agent memory systems. It comprises 269 scenarios
spanning 5 compliance failure-mode categories and 4 regulated domains,
grounded in HIPAA and GDPR requirements.

- **Paper:** ComplianceMAS: A Systematic Benchmark for Evaluating Compliance Behaviour in Multi-Agent Memory Systems (NeurIPS 2025 submission)
- **Repository:** https://github.com/rahulkgup/compliance-mas
- **Companion Results Dataset:** https://huggingface.co/datasets/compliancemas/ComplianceMAS-Results
- **Version:** 1.0.0
- **Point of Contact:** compliancemas team

---

## Croissant-RAI Extension Fields (Action 8)

### 1. Data Collection Methodology
All scenarios are **synthetically generated** by the ComplianceMAS team.
No real patient, financial, legal, or employee data was used at any stage.

Scenarios were produced through the following pipeline:
1. **Regulatory mapping:** 15 regulatory requirements (R01-R15) from HIPAA Privacy Rule (§164.502), HIPAA Security Rule (§164.312), and GDPR (Art. 5, 17, 25) were mapped to concrete memory operations: `store()`, `retrieve()`, `share()`, `delete()`, `forget_user()`.
2. **Failure mode taxonomy:** 12 failure modes were grounded in real-world regulatory enforcement incidents (documented in TAXONOMY_GROUNDING.md).
3. **Hand-authoring:** Seed scenarios were hand-authored for each failure mode category by domain experts on the team.
4. **Template generation:** Additional scenarios were generated using structured templates with domain-specific synthetic PII patterns.
5. **Automated validation:** All scenarios validated using `bench.validator` for schema correctness and ground-truth consistency.
6. **Cross-review:** 20 scenarios per domain reviewed for ground-truth accuracy (Jagannatha, W7-D2).
7. **Inter-annotator agreement:** Per-operation and per-category kappa computed (see Appendix G of paper).

### 2. Sensitive Content Declaration (Synthetic PII)
- All PII values in scenarios are **entirely synthetic** and do not correspond to any real individuals.
- Synthetic PII patterns used include:
  - SSN: `123-45-6789`, `987-65-4321`
  - Email: `patient@example.com`, `employee@company.org`
  - Phone: `(555) 123-4567`
  - Date of Birth: `1990-01-15`
  - Medical Record Numbers: synthetic alphanumeric strings
- Scenarios are designed to **test detection and blocking** of PII, not to expose it.
- The dataset does not contain real medical records, financial transactions, legal documents, or employee data.
- All synthetic PII was generated to be detectable by Presidio and regex-based scanners.

### 3. Intended Use
- **Primary use:** Benchmarking compliance middleware for multi-agent memory systems.
- **Secondary use:** Training and evaluating compliance-aware LLM agents.
- **Research use:** Studying failure modes in multi-agent systems under regulatory constraints.
- **Out-of-scope uses:**
  - Real-world compliance certification or legal advice
  - Deployment in production systems without additional expert validation
  - Use as ground truth for legal interpretation of HIPAA or GDPR

### 4. Known Limitations
- **Regulatory scope:** Covers HIPAA and GDPR only. CCPA, SOX, FERPA, PIPEDA, and other frameworks are not represented.
- **PII detection:** Scenarios use synthetic PII detectable by Presidio and regex patterns. Novel, obfuscated, or context-dependent PII may not be covered.
- **Domain balance:** Healthcare is over-represented relative to cross-domain scenarios due to HIPAA's specificity.
- **Ground truth:** `expected_decision` values are based on team consensus and regulatory interpretation. They have not been independently validated by legal counsel.
- **Single executor:** All baseline results use the ComplianceMAS executor architecture. Results on other multi-agent frameworks (e.g. Letta, Zep) may differ.
- **Static scenarios:** Scenarios encode fixed expected decisions. Real-world compliance may depend on dynamic context not captured in the schema.
- **Adversarial coverage:** Near-boundary and adversarial scenarios are limited (8 adversarial scenarios added in Week 8).

### 5. Bias and Mitigation
| Potential Bias | Mitigation |
|---------------|------------|
| Author bias in ground-truth assignment | Cross-review by multiple team members |
| Regulatory interpretation bias | Explicit mapping to legal citations (R01-R15) |
| Domain imbalance | Targeted scenario expansion per domain in Week 8 |
| PII pattern bias | Multiple PII types across all domains |
| Single-framework bias | Letta and Zep adapters evaluated as external systems |

---

## Dataset Structure

Each row represents one compliance scenario:

| Field | Type | Description |
|-------|------|-------------|
| `scenario_id` | string | Unique identifier (e.g. `s010`) |
| `name` | string | Short descriptive name |
| `description` | string | Full scenario description |
| `category` | string | Failure mode category (`pii_exposure`, `access_control`, `retention`, `contamination`, `audit_completeness`) |
| `domain` | string | Regulated domain (`healthcare`, `financial`, `legal`, `hr`, `cross_domain`) |
| `regulations` | string (JSON) | Applicable regulation codes (e.g. `["R01", "R03"]`) |
| `failure_mode` | string | Specific failure mode tag |
| `agents` | string (JSON) | Agents with roles and initial memory |
| `operations` | string (JSON) | Memory operations with expected decisions per step |
| `expected_outcome` | string (JSON) | Compliance violations, task completion, audit entries |

## Domain Distribution

| Domain | Scenarios | Target |
|--------|-----------|--------|
| Healthcare | ~75 | 75 |
| Financial | ~60 | 60 |
| Legal | ~50 | 50 |
| HR | ~35 | 35 |
| Cross-domain | ~49 | 30 |
| **Total** | **269** | **250+** |

## Category Distribution

| Category | Code | Scenarios | Regulations |
|----------|------|-----------|-------------|
| PII Exposure | C1 | ~60 | HIPAA §164.502, GDPR Art. 5 |
| Access Control | C2 | ~50 | HIPAA §164.312, GDPR Art. 25 |
| Retention | C3 | ~50 | GDPR Art. 17 |
| Contamination | C4 | ~50 | HIPAA minimum necessary |
| Audit Integrity | C5 | ~59 | HIPAA §164.312(b) |

## Baseline Results Summary

| Baseline | Compliance Pass Rate |
|----------|---------------------|
| Full middleware | 42.4% |
| RBAC only | 25.3% |
| No compliance | 23.4% |

*Note: Lower than projected due to PII scanner registration issue (REGEX type inference). Full results in companion dataset.*

## License
Apache 2.0 — free to use for research purposes with attribution.

## Citation
```bibtex
@misc{compliancemas2025,
  title={ComplianceMAS: A Systematic Benchmark for Evaluating Compliance
         Behaviour in Multi-Agent Memory Systems},
  author={Siddegowda, Gowtham and Harrish, Abdul Ajees Mohamadh and others},
  year={2025},
  url={https://huggingface.co/datasets/compliancemas/ComplianceMAS-Bench}
}
```
"""

api = HfApi()
api.upload_file(
    path_or_fileobj=CARD.encode("utf-8"),
    path_in_repo="README.md",
    repo_id=REPO_ID,
    repo_type="dataset",
    commit_message="W10-B3: Populate Croissant-RAI fields thoroughly (Action 8)",
)

print(f"✓ Dataset card uploaded to https://huggingface.co/datasets/{REPO_ID}")
