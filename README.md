# ComplianceMAS

**Compliance-Aware Memory for Multi-Agent LLM Systems**

[![codecov](https://codecov.io/gh/rahulkgup/compliance-mas/branch/main/graph/badge.svg)](https://codecov.io/gh/rahulkgup/compliance-mas)
[![CI](https://github.com/rahulkgup/compliance-mas/actions/workflows/ci.yml/badge.svg)](https://github.com/rahulkgup/compliance-mas/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

## Overview

ComplianceMAS is the first compliance-aware memory system and benchmark for multi-agent LLM deployments in regulated industries. It provides:

- **ComplianceMAS System**: Memory layer with PII detection, RBAC, retention enforcement, deletion propagation, and tamper-evident audit logging
- **ComplianceMAS-Bench**: 200 scenarios across 5 compliance categories mapped to HIPAA/GDPR requirements

## Quick Start

```bash
# Clone repository
git clone https://github.com/[org]/compliancemas.git
cd compliancemas

# Install uv (if needed)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install dependencies
uv sync --all-extras

# Run tests
uv run pytest

# Validate scenarios
uv run python -m bench.validator bench/scenarios/

# Run experiments (rule mode — default)
uv run python -m experiments.run \
    --scenario-dir bench/scenarios/ \
    --out runs/run_001/

# Run experiments in LLM mode (requires Ollama running locally)
ollama pull llama3.1:8b
uv run python -m experiments.run \
    --scenario-dir bench/scenarios/ \
    --out runs/run_001/ \
    --mode llm

# Use a different model or API base
uv run python -m experiments.run \
    --scenario-dir bench/scenarios/ \
    --out runs/run_001/ \
    --mode llm \
    --llm-model ollama/llama3.1:8b \
    --llm-api-base http://localhost:11434
```

## Demo Console

An interactive Streamlit app for exploring scenarios, inspecting compliance policies, and watching the audit trail in real time.

```bash
uv run streamlit run scripts/demo_app.py
```

The demo opens at `http://localhost:8501` and provides six tabs:

| Tab | What you see |
|---|---|
| **Overview** | Verdict (PASS/FAIL), operation counts, blocked count, audit entry count, agent table, operations table |
| **Scenario** | Metadata, expected outcome, full scenario JSON |
| **Policy** | Role-permission table for the scenario's domain, raw YAML |
| **Execution Trace** | Step-by-step cards showing each operation's actual vs. expected decision and the audit entries it produced |
| **Audit Log** | Full tamper-evident audit chain with breach flags |
| **Raw** | `ScenarioResult` object and raw audit JSONL |

Use the sidebar to select a **domain**, **scenario**, and **baseline** (`none` / `rbac` / `full`) before clicking **Run Scenario Demo**.

## Project Structure

```
compliancemas/
├── src/compliancemas/     # Core library
│   ├── memory/            # Memory API
│   ├── compliance/        # Compliance middleware
│   ├── audit/             # Audit logging
│   └── agents/            # Agent implementations
├── bench/                 # Benchmark
│   ├── scenarios/         # 200 scenarios
│   └── schema.py          # Scenario schema
├── experiments/           # Experiment runner
└── docs/                  # Documentation
```

## Documentation

- [Project Charter](docs/PROJECT_CHARTER.md)
- [Team Roles & Ownership](docs/TEAM_ROLES.md)
- [Tech Stack](docs/TECH_STACK.md)
- [Week 1 Tasks](docs/WEEK1_TASKS.md)

## License

Apache 2.0. See [LICENSE](LICENSE).

## Citation

```bibtex
@inproceedings{compliancemas2026,
  title={ComplianceMAS: Compliance-Aware Memory for Multi-Agent LLM Systems},
  author={...},
  booktitle={NeurIPS 2026 Datasets and Benchmarks Track},
  year={2026}
}
```
