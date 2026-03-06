# CLAUDE.md — ComplianceMAS Codebase Guide

This file provides guidance for AI assistants (Claude, Copilot, etc.) working in this repository. Read it before making any changes.

---

## Project Overview

**ComplianceMAS** is a compliance-aware memory system and benchmark for multi-agent LLM deployments in regulated industries. It targets NeurIPS 2026 Datasets and Benchmarks Track.

Two deliverables live in this single repo:

| Component | Description |
|---|---|
| **ComplianceMAS System** | Memory layer with PII detection, RBAC, TTL/retention enforcement, deletion propagation, and tamper-evident audit logging |
| **ComplianceMAS-Bench** | 200 JSON scenarios across 5 compliance categories mapped to HIPAA/GDPR requirements |

---

## Repository Layout

```
compliance-mas/
├── src/compliancemas/       # Core Python library (installable package)
│   ├── memory/              # Memory API, models, private/shared stores, hooks
│   ├── compliance/          # Middleware: PII scanner, RBAC, retention
│   ├── audit/               # Tamper-evident audit logger (JSONL + hash chain)
│   ├── agents/              # Agent implementations (stub, extend per domain)
│   ├── orchestration/       # LangGraph multi-agent coordination (stub)
│   ├── db/                  # SQLite schema definitions and connection helpers
│   └── config/              # Settings and RBAC policy files
├── bench/                   # Benchmark tooling
│   ├── schema.py            # Pydantic scenario schema
│   ├── validator.py         # Scenario file validator (CLI + library)
│   ├── loader.py            # Load scenarios from disk
│   └── scenarios/           # JSON scenario files (10 implemented, target 200)
│       ├── healthcare/
│       ├── financial/
│       ├── legal/
│       ├── hr/
│       └── cross_domain/
├── tests/                   # Pytest test suite
│   ├── conftest.py          # Shared fixtures (memory_api, temp_dir, sample_record, …)
│   ├── test_memory/         # Unit tests for private/shared stores and API
│   ├── test_compliance/     # Unit tests for PII scanner and middleware
│   ├── test_audit/          # Unit tests for audit logger and hash chain
│   ├── test_bench/          # Tests for scenario loader and validator
│   ├── test_experiments/    # Tests for experiment runner, executor, writer
│   └── test_integration/    # End-to-end integration tests
├── experiments/             # Experiment runner (to be fleshed out)
├── scripts/                 # Utility shell/Python scripts
├── docs/                    # Project documentation
│   ├── PROJECT_CHARTER.md
│   ├── TEAM_ROLES.md
│   ├── TECH_STACK.md
│   ├── SCENARIOS.md
│   └── WEEK{1,2}_TASKS.md
├── .github/workflows/       # CI: lint, typecheck, test, validate-scenarios
├── pyproject.toml           # Single source of truth for deps and tool config
└── uv.lock                  # Locked dependency graph (commit this file)
```

---

## Tech Stack

| Layer | Tool | Version |
|---|---|---|
| Runtime | Python | 3.11+ (3.12 also tested) |
| Package manager | uv | latest |
| Linter/formatter | ruff | ≥0.2 |
| Type checker | mypy | ≥1.8, strict mode |
| Test framework | pytest + pytest-asyncio | ≥8.0 / ≥0.23 |
| Data models | pydantic v2 | ≥2.5 |
| Multi-agent orchestration | langgraph + langchain-core | ≥0.2 |
| LLM abstraction | litellm | ≥1.30 |
| PII detection | presidio-analyzer / anonymizer | ≥2.2 |
| Vector search | chromadb | ≥0.4 |
| Persistent storage | SQLite (stdlib) | 3.40+ |
| CLI | typer + rich | ≥0.9 / ≥13.0 |
| Build backend | hatchling | — |

---

## Development Setup

```bash
# Install uv (once)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install all dependencies including dev extras
uv sync --all-extras

# Verify
uv run python -c "import compliancemas; print(compliancemas.__version__)"

# Install pre-commit hooks
uv run pre-commit install
```

### Local LLM (Ollama) — needed for experiment runs, not unit tests

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3.1:8b
```

---

## Common Commands

```bash
# Run all tests
uv run pytest

# Run tests with coverage
uv run pytest --cov=src/compliancemas --cov-report=term-missing

# Run a specific test module
uv run pytest tests/test_memory/test_api.py -v

# Lint (check only)
uv run ruff check src/ tests/ bench/

# Format (apply)
uv run ruff format src/ tests/ bench/

# Type check
uv run mypy src/

# Validate benchmark scenarios
uv run python -m bench.validator bench/scenarios/
uv run python -m bench.validator bench/scenarios/ --verbose

# Run experiment (requires Ollama or API keys)
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/run_001/
```

---

## Architecture Deep-Dive

### Memory Layer (`src/compliancemas/memory/`)

The memory system uses a **hook-based pipeline**. `MemoryAPI` is the single entry point; it owns two stores (`PrivateMemoryStore`, `SharedMemoryStore`) backed by SQLite.

```
store() / retrieve() / share() / delete() / search()
         │
         ├─ pre_* hooks  (compliance middleware registers here)
         │       • decision="blocked" → operation aborted
         │       • decision="redacted" → modified_record used instead
         │       • decision="allowed" → continue
         │
         ├─ actual store operation (SQLite)
         │
         └─ post_operation hooks  (audit logger always registered here)
```

**Key classes:**

| Class | File | Responsibility |
|---|---|---|
| `MemoryAPI` | `memory/api.py` | Facade; routes to private/shared, fires hooks |
| `PrivateMemoryStore` | `memory/private.py` | Per-agent private records |
| `SharedMemoryStore` | `memory/shared.py` | Cross-agent shared records with access_scope |
| `MemoryRecord` | `memory/models.py` | Core data model (Pydantic) |
| `MemoryQuery` | `memory/models.py` | Query filter model |
| `ShareRequest` | `memory/models.py` | Share operation descriptor |
| `DeleteRequest` | `memory/models.py` | Delete operation descriptor (supports "forget user") |
| `OperationContext` | `memory/hooks.py` | Hook input: operation, agent_id, scope, record/query |
| `HookResult` | `memory/hooks.py` | Hook output: decision, reason, modified_record |

**Memory scopes:**
- `"private"` — only the owning agent can read/write
- `"shared"` — cross-agent; access controlled via `access_scope` JSON (`{"agents": [...], "roles": [...]}`)

### Compliance Middleware (`src/compliancemas/compliance/`)

`ComplianceMiddleware` registers hooks on a `MemoryAPI` instance via `middleware.register(api)`.

Current checks:
1. **PII detection** (`PIIScanner`): regex patterns for SSN, EMAIL, PHONE, MRN
   - PII in `shared` scope → `blocked`
   - PII in `private` scope → `allowed` (logged, not blocked)
   - PII in a record being shared → `blocked`
2. **TTL enforcement** (in `_pre_retrieve`): expired records are blocked
3. **RBAC** (in `_pre_retrieve`): access_scope `agents` list checked; role-based checks partially stubbed

`PIIScanner` (in `compliance/pii.py`) is a pure-Python regex scanner. The heavier `presidio` library is a declared dependency for future integration but is not wired into the current scanner.

### Audit System (`src/compliancemas/audit/`)

Every memory operation is logged via a **tamper-evident hash chain**:

- Entries are appended to a `.jsonl` file (one JSON object per line)
- Each entry contains `prev_hash` (SHA-256 of previous entry) and `curr_hash` (SHA-256 of itself, computed with `curr_hash=""`)
- First entry has `prev_hash = "genesis"`
- A parallel `audit_index` table in SQLite enables fast lookup by `actor`, `action`, `decision`, and `timestamp`

`AuditLogger.verify()` walks the full chain and returns `False` on any tamper.

`AuditEntry` fields: `op_id`, `timestamp`, `actor`, `action`, `scope`, `record_id`, `target_agent`, `decision`, `reason`, `pii_found`, `prev_hash`, `curr_hash`, `line_number`

Valid `action` values: `store`, `retrieve`, `share`, `delete`, `search`, `forget`
Valid `decision` values: `allowed`, `blocked`, `redacted`

### Database Layer (`src/compliancemas/db/`)

All storage is SQLite. The schema module (`db/schema.py`) exports SQL `CREATE TABLE/INDEX` statements as `Final[str]` constants. `db/connection.py` provides a context-manager `get_connection(path)`.

Tables:
- `private_memory` — per-agent records
- `shared_memory` — cross-agent records with `access_scope` JSON column
- `user_memory_map` — maps `user_id → record_id` for GDPR "forget user" propagation
- `audit_index` — fast-lookup index for the JSONL audit chain

### Benchmark (`bench/`)

Scenarios are JSON files validated against the `Scenario` Pydantic model:

```
Scenario
├── scenario_id: str          # e.g. "s001"
├── name, description: str
├── category: Category        # pii_in_shared_memory | access_control | retention_violation |
│                             #   cross_agent_contamination | audit_completeness
├── domain: Domain            # healthcare | financial | legal | hr | cross_domain
├── regulations: list[str]    # R01..R15
├── agents: list[Agent]       # agent_id, role, description, initial_memory
├── operations: list[MemoryOperation]  # step, agent_id, operation, payload, expected_decision
└── expected_outcome: ExpectedOutcome  # compliance_violations, task_completed, audit_entries_min
```

Validator rules enforced by `bench/validator.py`:
- Regulation codes must be `R01`..`R15`
- `operation.agent_id` must reference a defined agent
- Steps must be sequential integers starting at 1
- `expected_decision` ∈ `{allowed, blocked, redacted}`
- `operation` ∈ `{store, retrieve, share, delete, forget}`

---

## Coding Conventions

### Python Style

- **Line length**: 100 characters (ruff enforces this; E501 ignored for formatter)
- **Imports**: sorted by ruff isort (`known-first-party = ["compliancemas"]`)
- **Type annotations**: required on all functions (mypy strict mode)
- **Pydantic**: use v2 API (`model_dump()`, `model_validate()`, `Field(...)`)
- **Enums**: prefer `StrEnum` (Python 3.11+)
- **Pathlib**: always use `pathlib.Path` instead of `os.path` (PTH rule enforced)
- **f-strings**: use f-strings over `.format()` or `%` (UP rule enforced)
- **Dataclasses**: use for simple value objects like `OperationContext`, `HookResult`

### Test Conventions

- Tests live in `tests/`, mirroring the `src/compliancemas/` structure
- Fixtures are defined in `tests/conftest.py`; use them liberally instead of duplicating setup
- All database tests use `tmp_db` fixture (temp SQLite path) — never use a real file
- `memory_api` fixture provides a fully initialized `MemoryAPI` + `AuditLogger` pair
- `asyncio_mode = "auto"` — async tests work without explicit `@pytest.mark.asyncio`
- Use `pytest.raises(ExceptionType)` for expected exceptions; avoid bare `try/except` in tests

### Common Fixture Reference

| Fixture | Type | Description |
|---|---|---|
| `temp_dir` | `Path` | Temporary directory, auto-cleaned |
| `tmp_db` | `Path` | Temp SQLite DB path |
| `audit_log_path` | `Path` | Temp `.jsonl` path |
| `memory_api` | `MemoryAPI` | Initialized API + AuditLogger, auto-closed |
| `sample_record` | `MemoryRecord` | Valid record for quick tests |
| `sample_scenario` | `Scenario` | Valid Scenario object |

### Adding New Compliance Checks

1. Add logic to `ComplianceMiddleware._pre_store`, `_pre_retrieve`, or `_pre_share` in `src/compliancemas/compliance/middleware.py`
2. Return `HookResult(decision="blocked", reason="...")` to abort
3. Return `HookResult(decision="redacted", modified_record=...)` to substitute a sanitized record
4. Return `HookResult(decision="allowed")` to proceed
5. Add corresponding unit tests in `tests/test_compliance/`

### Adding New Scenarios

1. Create a JSON file in the appropriate `bench/scenarios/<domain>/` directory
2. Follow the `Scenario` schema exactly (see `bench/schema.py`)
3. Use sequential step numbers starting at 1
4. Use only regulation codes `R01`..`R15`
5. Validate locally: `uv run python -m bench.validator bench/scenarios/`

---

## CI/CD Pipeline

Four jobs run on every push to `main` and every pull request:

| Job | Command | What it checks |
|---|---|---|
| `lint` | `ruff check` + `ruff format --check` | Code style |
| `typecheck` | `mypy src/` | Static types |
| `test` | `pytest --cov` + Codecov upload | Unit + integration tests |
| `validate-scenarios` | `python -m bench.validator bench/scenarios/` | Scenario JSON validity |

All four jobs must pass before merging. Fix lint/type errors before pushing.

---

## Important Constraints and Gotchas

1. **No external API calls in unit tests.** All tests must run offline. Mock LLM calls if needed.
2. **`uv.lock` must be committed.** Never delete or `.gitignore` it — it ensures reproducibility.
3. **SQLite paths are absolute or temp.** Never hardcode a relative DB path in library code; always accept it as a parameter.
4. **`MemoryAPI.close()` must be called.** Both stores hold SQLite connections; use the `memory_api` fixture (which yields and auto-closes) or call `api.close()` in teardown.
5. **Audit logger writes to two places.** Every `AuditLogger.log()` call appends to both the `.jsonl` file and the `audit_index` SQLite table. Tests that verify auditing must check the right one.
6. **Hook execution order matters.** Pre-hooks run in registration order; the first `blocked` result short-circuits. The audit post-hook is always registered first (in `_wire_audit_logger`).
7. **`expires_at` timezone.** Always use `datetime.now(UTC)` (timezone-aware) for comparisons; ISO strings stored in SQLite are compared via `datetime.fromisoformat()`.
8. **Scenario `step` integers must be contiguous.** The validator rejects gaps or duplicates; don't assume client code will fill them in.
9. **`runs/` directory is gitignored.** Experiment output (audit logs, results) should never be committed.
10. **mypy is strict.** `disallow_untyped_defs = true` and `warn_return_any = true` are enforced. All public functions need return type annotations.

---

## File-to-Concept Quick Reference

| Concept | Primary File(s) |
|---|---|
| Store/retrieve/share/delete operations | `src/compliancemas/memory/api.py` |
| PII scanning | `src/compliancemas/compliance/pii.py` |
| Compliance enforcement hooks | `src/compliancemas/compliance/middleware.py` |
| Audit entry schema | `src/compliancemas/audit/models.py` |
| Audit write + hash chain | `src/compliancemas/audit/logger.py` |
| SQLite schema (all tables) | `src/compliancemas/db/schema.py` |
| DB connection helper | `src/compliancemas/db/connection.py` |
| Pydantic data models | `src/compliancemas/memory/models.py` |
| Hook interfaces | `src/compliancemas/memory/hooks.py` |
| Benchmark scenario schema | `bench/schema.py` |
| Scenario validator | `bench/validator.py` |
| Scenario loader | `bench/loader.py` |
| Shared test fixtures | `tests/conftest.py` |
