# ComplianceMAS

**Compliance-Aware Memory for Multi-Agent LLM Systems**

[![codecov](https://codecov.io/gh/rahulkgup/compliance-mas/branch/main/graph/badge.svg)](https://codecov.io/gh/rahulkgup/compliance-mas)
[![CI](https://github.com/rahulkgup/compliance-mas/actions/workflows/ci.yml/badge.svg)](https://github.com/rahulkgup/compliance-mas/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

## Overview

ComplianceMAS (ComMAS) evaluates access controls and answer accuracy in shared agent memory.

- **ComplianceMAS** is a memory layer with PII detection, RBAC, retention enforcement, deletion propagation, and tamper-evident audit logging
- **ComplianceMAS-Bench** contains 274 synthetic scenarios across five categories. Policy tags indicate design intent.
- [Shared-memory experiments](experiments/commas/) include the two-model study, grouped results and offline verification steps.

## Quick Start

```bash
# Clone repository
git clone --branch research/memory-conformance https://github.com/rahulkgup/compliance-mas.git
cd compliance-mas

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

## Project Structure

```
compliance-mas/
├── src/compliancemas/     # Core library
│   ├── memory/            # Memory API
│   ├── compliance/        # Compliance middleware
│   ├── audit/             # Audit logging
│   └── agents/            # Agent implementations
├── bench/                 # Benchmark
│   ├── scenarios/         # 274 scenarios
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

For this research snapshot, cite the [code repository](https://github.com/rahulkgup/compliance-mas) and the exact commit used to reproduce the results.
