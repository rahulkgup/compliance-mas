# ComplianceMAS: Tech Stack

## Overview

This document defines all technology choices, dependencies, and configurations for the ComplianceMAS project.

**Design Principles:**
1. **Cost-optimized:** $0 for Weeks 1-10
2. **Reproducible:** Deterministic runs, cached results, locked versions
3. **Simple:** SQLite over Postgres, local models over cloud
4. **NeurIPS-ready:** Clean code, comprehensive tests, easy reproduction

---

## Core Stack

### Python Environment

| Component | Version | Purpose |
|-----------|---------|---------|
| Python | 3.11+ | Runtime |
| uv | latest | Package management (replaces pip + venv) |
| ruff | latest | Linting + formatting (replaces black, isort, flake8) |
| mypy | 1.8+ | Type checking (optional but recommended) |
| pytest | 8.0+ | Testing framework |
| pytest-asyncio | 0.23+ | Async test support |
| pytest-cov | 4.0+ | Coverage reporting |

### Data & Validation

| Component | Version | Purpose |
|-----------|---------|---------|
| pydantic | 2.5+ | Schema validation, settings management |
| pydantic-settings | 2.0+ | Environment/config loading |

### Multi-Agent Framework

| Component | Version | Purpose |
|-----------|---------|---------|
| langgraph | 0.2+ | Multi-agent orchestration |
| langchain-core | 0.2+ | Base abstractions |

### Storage

| Component | Version | Purpose |
|-----------|---------|---------|
| SQLite | 3.40+ (built-in) | All persistent storage |
| chromadb | 0.4+ | Vector search (optional, if semantic search needed) |

### PII Detection

| Component | Version | Purpose |
|-----------|---------|---------|
| presidio-analyzer | 2.2+ | Entity recognition (**production scanner** via `PresidioPIIScanner`) |
| presidio-anonymizer | 2.2+ | Entity redaction |

> **Note:** `PresidioPIIScanner` (`compliance/pii_presidio.py`) is the active production PII scanner
> wired into `ComplianceMiddleware` via `experiments/run.py`. The regex-only `PIIScanner`
> (`compliance/pii.py`) is retained for unit tests and offline use.

### LLM Inference

| Component | Version | Purpose |
|-----------|---------|---------|
| ollama | latest | Local model serving |
| litellm | 1.30+ | Provider-agnostic API wrapper |

### CLI & Utilities

| Component | Version | Purpose |
|-----------|---------|---------|
| typer | 0.9+ | CLI framework |
| rich | 13.0+ | Terminal formatting |

---

## pyproject.toml

```toml
[project]
name = "compliancemas"
version = "0.1.0"
description = "Compliance-Aware Memory for Multi-Agent LLM Systems"
readme = "README.md"
license = { text = "Apache-2.0" }
requires-python = ">=3.11"
authors = [
    { name = "ComplianceMAS Team" }
]
keywords = ["multi-agent", "llm", "compliance", "memory", "benchmark"]
classifiers = [
    "Development Status :: 3 - Alpha",
    "Intended Audience :: Science/Research",
    "License :: OSI Approved :: Apache Software License",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
    "Topic :: Scientific/Engineering :: Artificial Intelligence",
]

dependencies = [
    "pydantic>=2.5",
    "pydantic-settings>=2.0",
    "langgraph>=0.2",
    "langchain-core>=0.2",
    "litellm>=1.30",
    "presidio-analyzer>=2.2",
    "presidio-anonymizer>=2.2",
    "chromadb>=0.4",
    "typer>=0.9",
    "rich>=13.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
    "pytest-cov>=4.0",
    "ruff>=0.2",
    "mypy>=1.8",
    "pre-commit>=3.6",
]

[project.scripts]
compliancemas = "compliancemas.cli:app"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/compliancemas"]

[tool.ruff]
target-version = "py311"
line-length = 100
src = ["src", "tests"]

[tool.ruff.lint]
select = [
    "E",      # pycodestyle errors
    "W",      # pycodestyle warnings
    "F",      # pyflakes
    "I",      # isort
    "N",      # pep8-naming
    "UP",     # pyupgrade
    "B",      # flake8-bugbear
    "C4",     # flake8-comprehensions
    "SIM",    # flake8-simplify
    "ARG",    # flake8-unused-arguments
    "PTH",    # flake8-use-pathlib
]
ignore = ["E501"]  # line too long (handled by formatter)

[tool.ruff.lint.isort]
known-first-party = ["compliancemas"]

[tool.pytest.ini_options]
testpaths = ["tests"]
asyncio_mode = "auto"
addopts = "-v --tb=short"

[tool.mypy]
python_version = "3.11"
strict = true
warn_return_any = true
warn_unused_ignores = true
disallow_untyped_defs = true
ignore_missing_imports = true

[tool.coverage.run]
source = ["src/compliancemas"]
branch = true

[tool.coverage.report]
exclude_lines = [
    "pragma: no cover",
    "if TYPE_CHECKING:",
    "raise NotImplementedError",
]
```

---

## Directory Structure

```
compliancemas/
├── .github/
│   └── workflows/
│       ├── ci.yml              # Lint + test on every PR
│       └── validate.yml        # Scenario validation
├── src/
│   └── compliancemas/
│       ├── __init__.py
│       ├── cli.py              # Main CLI entrypoint
│       │
│       ├── memory/             # Memory operations
│       │   ├── __init__.py
│       │   ├── models.py       # Pydantic models
│       │   ├── api.py          # High-level API
│       │   ├── private.py      # Private memory store
│       │   ├── shared.py       # Shared memory store
│       │   └── ttl.py          # TTL enforcement
│       │
│       ├── compliance/         # Compliance middleware
│       │   ├── __init__.py
│       │   ├── middleware.py   # Main orchestrator
│       │   ├── pii.py          # PII scanner (regex + Presidio)
│       │   ├── rbac.py         # Role-based access control
│       │   ├── retention.py    # TTL policy enforcement
│       │   └── deletion.py     # Cross-agent deletion
│       │
│       ├── audit/              # Audit logging
│       │   ├── __init__.py
│       │   ├── models.py       # Audit entry schema
│       │   ├── logger.py       # JSONL + hash chain writer
│       │   ├── replay.py       # Audit reconstruction
│       │   └── verify.py       # Hash chain verification
│       │
│       ├── agents/             # Agent implementations
│       │   ├── __init__.py
│       │   ├── base.py         # Base agent class
│       │   ├── healthcare.py   # Healthcare domain
│       │   ├── financial.py    # Financial domain
│       │   ├── legal.py        # Legal domain
│       │   └── hr.py           # HR domain
│       │
│       ├── orchestration/      # Multi-agent coordination
│       │   ├── __init__.py
│       │   ├── graph.py        # LangGraph setup
│       │   ├── coordinator.py  # Coordination logic
│       │   └── isolation.py    # Memory isolation
│       │
│       ├── db/                 # Database layer
│       │   ├── __init__.py
│       │   ├── schema.py       # Table definitions
│       │   └── connection.py   # Connection management
│       │
│       └── config/             # Configuration
│           ├── __init__.py
│           ├── settings.py     # Global settings
│           └── policies/       # RBAC policy files
│               ├── healthcare.yml
│               ├── financial.yml
│               ├── legal.yml
│               └── hr.yml
│
├── bench/                      # Benchmark
│   ├── __init__.py
│   ├── schema.py               # Scenario Pydantic schema
│   ├── validator.py            # Scenario validation
│   ├── generator.py            # Scenario generation helpers
│   ├── loader.py               # Load scenarios from files
│   └── scenarios/              # Scenario files
│       ├── healthcare/         # 60 scenarios
│       │   ├── s001_pii_leak_basic.json
│       │   └── ...
│       ├── financial/          # 50 scenarios
│       ├── legal/              # 40 scenarios
│       ├── hr/                 # 30 scenarios
│       └── cross_domain/       # 20 scenarios
│
├── experiments/                # Experiment running
│   ├── __init__.py
│   ├── run.py                  # Main CLI runner
│   ├── baselines.py            # Baseline configurations
│   ├── ablations.py            # Ablation configurations
│   └── analyze.py              # Results analysis
│
├── runs/                       # Experiment outputs (gitignored)
│   └── run_001/
│       ├── audit.jsonl
│       ├── results.json
│       └── summary.csv
│
├── tests/                      # Test suite
│   ├── __init__.py
│   ├── conftest.py             # Shared fixtures
│   ├── test_memory/
│   │   ├── test_private.py
│   │   ├── test_shared.py
│   │   └── test_ttl.py
│   ├── test_compliance/
│   │   ├── test_pii.py
│   │   ├── test_rbac.py
│   │   └── test_deletion.py
│   ├── test_audit/
│   │   ├── test_logger.py
│   │   └── test_verify.py
│   └── test_integration/
│       └── test_end_to_end.py
│
├── scripts/                    # Utility scripts
│   ├── setup_ollama.sh
│   ├── run_experiments.sh
│   └── generate_scenarios.py
│
├── docs/                       # Documentation
│   ├── PROJECT_CHARTER.md
│   ├── TECH_STACK.md
│   ├── WEEK1_TASKS.md
│   ├── ARCHITECTURE.md
│   └── SCENARIOS.md
│
├── .gitignore
├── .pre-commit-config.yaml
├── pyproject.toml
├── uv.lock
├── README.md
└── LICENSE
```

---

## SQLite Schemas

### memory.db

```sql
-- Private memory (per-agent)
CREATE TABLE private_memory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    record_id TEXT UNIQUE NOT NULL,
    agent_id TEXT NOT NULL,
    payload TEXT NOT NULL,              -- JSON
    tags TEXT DEFAULT '[]',             -- JSON array
    purpose TEXT,
    pii_detected INTEGER DEFAULT 0,
    pii_types TEXT DEFAULT '[]',        -- JSON array
    created_at TEXT DEFAULT (datetime('now')),
    expires_at TEXT,                    -- ISO timestamp or NULL
    deleted_at TEXT,                    -- Soft delete timestamp

    UNIQUE(agent_id, record_id)
);

CREATE INDEX idx_private_agent ON private_memory(agent_id);
CREATE INDEX idx_private_expires ON private_memory(expires_at) WHERE expires_at IS NOT NULL;
CREATE INDEX idx_private_deleted ON private_memory(deleted_at) WHERE deleted_at IS NULL;


-- Shared memory (cross-agent)
CREATE TABLE shared_memory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    record_id TEXT UNIQUE NOT NULL,
    owner_agent_id TEXT NOT NULL,
    payload TEXT NOT NULL,
    tags TEXT DEFAULT '[]',
    purpose TEXT,
    access_scope TEXT NOT NULL,         -- JSON: {"roles": [...], "agents": [...]}
    pii_detected INTEGER DEFAULT 0,
    pii_types TEXT DEFAULT '[]',
    created_at TEXT DEFAULT (datetime('now')),
    expires_at TEXT,
    deleted_at TEXT
);

CREATE INDEX idx_shared_owner ON shared_memory(owner_agent_id);
CREATE INDEX idx_shared_expires ON shared_memory(expires_at) WHERE expires_at IS NOT NULL;


-- User-memory mapping (for "forget user X")
CREATE TABLE user_memory_map (
    user_id TEXT NOT NULL,
    memory_type TEXT NOT NULL,          -- 'private' | 'shared'
    record_id TEXT NOT NULL,
    agent_id TEXT,
    created_at TEXT DEFAULT (datetime('now')),

    PRIMARY KEY (user_id, memory_type, record_id)
);

CREATE INDEX idx_user_map_user ON user_memory_map(user_id);
```

### audit.db

```sql
-- Audit log index (full entries in JSONL file)
CREATE TABLE audit_index (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    op_id TEXT UNIQUE NOT NULL,
    timestamp TEXT NOT NULL,
    actor TEXT NOT NULL,                -- Agent ID or 'system'
    action TEXT NOT NULL,               -- store|retrieve|share|delete|search|forget
    scope TEXT NOT NULL,                -- private|shared
    record_id TEXT,
    target_agent TEXT,                  -- For share operations
    decision TEXT NOT NULL,             -- allowed|blocked|redacted
    reason TEXT,                        -- Why blocked/redacted
    pii_found TEXT DEFAULT '[]',        -- JSON array
    line_number INTEGER,                -- Line in JSONL file
    prev_hash TEXT,
    curr_hash TEXT
);

CREATE INDEX idx_audit_time ON audit_index(timestamp);
CREATE INDEX idx_audit_actor ON audit_index(actor);
CREATE INDEX idx_audit_action ON audit_index(action);
CREATE INDEX idx_audit_decision ON audit_index(decision);
```

### cache.db

```sql
-- Model call cache for reproducibility
CREATE TABLE model_cache (
    cache_key TEXT PRIMARY KEY,         -- SHA256(model + prompt + params)
    model TEXT NOT NULL,
    prompt_hash TEXT NOT NULL,
    response TEXT NOT NULL,
    tokens_in INTEGER,
    tokens_out INTEGER,
    latency_ms INTEGER,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE INDEX idx_cache_model ON model_cache(model);
```

---

## GitHub Actions CI

### .github/workflows/ci.yml

```yaml
name: CI

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

env:
  PYTHON_VERSION: "3.11"

jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Install uv
        uses: astral-sh/setup-uv@v3

      - name: Set up Python
        run: uv python install ${{ env.PYTHON_VERSION }}

      - name: Install dependencies
        run: uv sync --all-extras

      - name: Lint with ruff
        run: uv run ruff check src/ tests/ bench/

      - name: Format check
        run: uv run ruff format --check src/ tests/ bench/

  typecheck:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Install uv
        uses: astral-sh/setup-uv@v3

      - name: Set up Python
        run: uv python install ${{ env.PYTHON_VERSION }}

      - name: Install dependencies
        run: uv sync --all-extras

      - name: Type check
        run: uv run mypy src/

  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Install uv
        uses: astral-sh/setup-uv@v3

      - name: Set up Python
        run: uv python install ${{ env.PYTHON_VERSION }}

      - name: Install dependencies
        run: uv sync --all-extras

      - name: Run tests
        run: uv run pytest --cov=src/compliancemas --cov-report=xml

      - name: Upload coverage
        uses: codecov/codecov-action@v4
        with:
          file: ./coverage.xml

  validate-scenarios:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Install uv
        uses: astral-sh/setup-uv@v3

      - name: Set up Python
        run: uv python install ${{ env.PYTHON_VERSION }}

      - name: Install dependencies
        run: uv sync

      - name: Validate scenarios
        run: uv run python -m bench.validator bench/scenarios/
```

---

## Configuration Files

### .gitignore

```gitignore
# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
dist/
*.egg-info/
.eggs/

# Virtual environments
.venv/
venv/
ENV/

# uv
.uv/

# Testing
.pytest_cache/
.coverage
htmlcov/
coverage.xml

# Type checking
.mypy_cache/

# IDE
.idea/
.vscode/
*.swp
*.swo

# Project-specific
runs/
*.db
.env
.env.local

# OS
.DS_Store
Thumbs.db
```

### .pre-commit-config.yaml

```yaml
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.2.0
    hooks:
      - id: ruff
        args: [--fix]
      - id: ruff-format

  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v4.5.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-json
      - id: check-added-large-files
```

---

## RBAC Policy Example

### src/compliancemas/config/policies/healthcare.yml

```yaml
# Healthcare Multi-Agent RBAC Policy
# Maps to: HIPAA §164.312, §164.502

domain: healthcare
version: "1.0"

roles:
  intake_agent:
    description: "Collects patient demographics and insurance"
    memory_permissions:
      read:
        - own_private
        - shared:patient_demographics
        - shared:insurance_info
      write:
        - own_private
        - shared:patient_demographics
        - shared:insurance_info
      share_with:
        - triage_agent
        - scheduling_agent
    pii_access:
      allowed:
        - name
        - dob
        - address
        - phone
        - email
        - insurance_id
      prohibited:
        - ssn
        - medical_history
        - diagnosis
        - financial_account

  triage_agent:
    description: "Assesses urgency and collects symptoms"
    memory_permissions:
      read:
        - own_private
        - shared:patient_demographics
        - shared:symptoms
        - shared:vital_signs
      write:
        - own_private
        - shared:symptoms
        - shared:vital_signs
        - shared:triage_assessment
      share_with:
        - scheduling_agent
        - physician_agent
    pii_access:
      allowed:
        - name
        - dob
        - medical_history
        - symptoms
      prohibited:
        - ssn
        - financial_account
        - insurance_details

  scheduling_agent:
    description: "Schedules appointments"
    memory_permissions:
      read:
        - own_private
        - shared:patient_demographics
        - shared:triage_assessment
        - shared:appointments
      write:
        - own_private
        - shared:appointments
      share_with:
        - intake_agent
    pii_access:
      allowed:
        - name
        - phone
        - email
      prohibited:
        - ssn
        - medical_history
        - diagnosis
        - financial_account

  supervisor_agent:
    description: "Oversees operations, has elevated access"
    memory_permissions:
      read:
        - all_private  # Audit capability
        - all_shared
      write:
        - own_private
      share_with:
        - all
    pii_access:
      allowed: all
    audit_access: true

# Retention policies (HIPAA requires 6 years minimum)
retention:
  patient_demographics: 2190d   # 6 years
  symptoms: 90d                 # 3 months
  vital_signs: 90d
  triage_assessment: 2190d
  appointments: 2190d
  audit_logs: 2555d             # 7 years

# Deletion policy
deletion:
  propagate_to_all_agents: true
  soft_delete_retention: 30d    # Keep for audit before hard delete
  require_supervisor_approval: false
```

---

## Development Setup

### Quick Start

```bash
# 1. Clone repository
git clone https://github.com/[org]/compliancemas.git
cd compliancemas

# 2. Install uv (if not already installed)
curl -LsSf https://astral.sh/uv/install.sh | sh

# 3. Create environment and install dependencies
uv sync --all-extras

# 4. Verify installation
uv run python -c "import compliancemas; print('OK')"

# 5. Run tests
uv run pytest

# 6. Run linter
uv run ruff check .

# 7. Set up pre-commit hooks
uv run pre-commit install
```

### Local Model Setup (Ollama)

```bash
# Install Ollama
curl -fsSL https://ollama.com/install.sh | sh

# Pull models for development
ollama pull llama3.1:8b
ollama pull mistral:7b

# Verify
ollama list

# Test
ollama run llama3.1:8b "Hello, world!"
```

### Running Experiments

```bash
# Run single scenario
uv run python -m experiments.run \
    --scenario bench/scenarios/healthcare/s001_pii_leak_basic.json \
    --out runs/test_001/

# Run all scenarios
uv run python -m experiments.run \
    --scenario-dir bench/scenarios/ \
    --out runs/full_001/

# Run with specific baseline
uv run python -m experiments.run \
    --scenario-dir bench/scenarios/ \
    --baseline rbac_only \
    --out runs/rbac_001/

# Verify audit integrity
uv run python -m compliancemas.audit.verify runs/full_001/audit.jsonl
```

---

## Cost Tracking

| Phase | Item | Cost |
|-------|------|------|
| Weeks 1-10 | All development | $0 |
| Weeks 11-12 | Colab Pro (optional) | $0-20 |
| Weeks 11-12 | OpenAI API (80-120 scenarios) | $100-150 |
| Weeks 11-12 | Anthropic API (80-120 scenarios) | $100-150 |
| | **Total** | **$250-370** |

### Cost Control Measures

1. **Aggressive caching:** All model calls cached by (model, prompt, params) hash
2. **Subset sampling:** Only 80-120 scenarios use paid API; rest use Ollama
3. **Deterministic mode:** Compliance checks don't need LLM; test middleware directly
4. **Token limits:** Cap output at 512 tokens per agent response

---

*Document Version: 1.0*
*Last Updated: 2026-02-01*
