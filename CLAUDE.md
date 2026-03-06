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
│   ├── memory/              # Memory API, models, private/shared stores, hooks, exceptions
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
│   └── scenarios/           # JSON scenario files (11 implemented, target 200)
│       ├── healthcare/      # s001, s005, s006
│       ├── financial/       # s002, s007
│       ├── legal/           # s003, s008
│       ├── hr/              # s004, s009
│       └── cross_domain/    # s010, s011
├── tests/                   # Pytest test suite
│   ├── conftest.py          # Shared fixtures (memory_api, temp_dir, sample_record, …)
│   ├── test_memory/         # Unit tests for private/shared stores and API
│   ├── test_compliance/     # Unit tests for PII scanner and middleware
│   ├── test_audit/          # Unit tests for audit logger and hash chain
│   ├── test_bench/          # Tests for scenario loader and validator
│   ├── test_db/             # Tests for SQLite connection and schema helpers
│   ├── test_experiments/    # Tests for experiment runner, executor, writer
│   └── test_integration/    # End-to-end integration tests
├── experiments/             # Experiment runner (fully implemented)
│   ├── run.py               # Typer CLI entry point; baseline selection; progress bar
│   ├── executor.py          # ScenarioExecutor: maps scenario ops to MemoryAPI calls
│   └── writer.py            # write_results(): produces results.json + summary.csv
├── scripts/                 # Utility shell/Python scripts
├── docs/                    # Project documentation
│   ├── PROJECT_CHARTER.md
│   ├── TEAM_ROLES.md
│   ├── TECH_STACK.md
│   ├── SCENARIOS.md
│   ├── SIGNIFICANCE.md      # National significance / regulatory context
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

# Run all scenarios with full compliance enforcement (default)
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/run_001/

# Run a single scenario
uv run python -m experiments.run --scenario bench/scenarios/healthcare/s001_pii_leak_basic.json --out runs/s001/

# Run with a specific baseline: none | rbac | full
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/run_001/ --baseline rbac
```

---

## Architecture Deep-Dive

### Memory Layer (`src/compliancemas/memory/`)

The memory system uses a **hook-based pipeline**. `MemoryAPI` is the single entry point; it owns two stores (`PrivateMemoryStore`, `SharedMemoryStore`) backed by SQLite. **`AuditLogger` is a required constructor argument** — it is wired as a built-in post-operation hook automatically.

```
store() / retrieve() / share() / delete() / search()
         │
         ├─ pre_* hooks  (compliance middleware registers here)
         │       • decision="blocked" → operation aborted (returns HookResult or raises PermissionError)
         │       • decision="redacted" → modified_record used instead (store only)
         │       • decision="allowed" → continue
         │
         ├─ actual store operation (SQLite)
         │
         └─ post_operation hooks  (audit logger always registered here via _wire_audit_logger)
```

**Key classes:**

| Class | File | Responsibility |
|---|---|---|
| `MemoryAPI` | `memory/api.py` | Facade; routes to private/shared, fires hooks; requires `audit_logger` |
| `PrivateMemoryStore` | `memory/private.py` | Per-agent private records |
| `SharedMemoryStore` | `memory/shared.py` | Cross-agent shared records with access_scope |
| `MemoryRecord` | `memory/models.py` | Core data model (Pydantic); `payload` requires `min_length=1` |
| `MemoryQuery` | `memory/models.py` | Query filter model |
| `ShareRequest` | `memory/models.py` | Share operation descriptor |
| `DeleteRequest` | `memory/models.py` | Delete operation descriptor (supports "forget user") |
| `OperationContext` | `memory/hooks.py` | Hook input: operation, agent_id, scope, record/query |
| `HookResult` | `memory/hooks.py` | Hook output: decision, reason, modified_record |
| `DuplicateRecordError` | `memory/exceptions.py` | Raised on duplicate `record_id` in store |
| `RecordNotFoundError` | `memory/exceptions.py` | Raised when share source record is missing |

**Memory scopes:**
- `"private"` — only the owning agent can read/write
- `"shared"` — cross-agent; access controlled via `access_scope` dict (`{"agents": [...], "roles": [...]}`)

**MemoryAPI constructor signature:**
```python
api = MemoryAPI(db_path=Path("my.db"), audit_logger=logger)
```

**Hook registration methods:**
- `add_pre_store_hook(hook)` — `blocked` returns `HookResult`; `redacted` substitutes `modified_record`
- `add_pre_retrieve_hook(hook)` — `blocked` raises `PermissionError`
- `add_pre_delete_hook(hook)` — `blocked` raises `PermissionError`
- `add_pre_share_hook(hook)` — `blocked` raises `PermissionError`
- `add_post_retrieve_hook(hook)` — receives `(ctx, records)`, returns filtered/redacted record list
- `add_post_operation_hook(hook)` — receives `(ctx, result)`, used for audit logging

**MemoryAPI.store() return type** is `str | HookResult`: returns the `record_id` string on success, or a `HookResult` with `decision="blocked"` if a pre-store hook blocked it.

### Compliance Middleware (`src/compliancemas/compliance/`)

`ComplianceMiddleware` registers hooks on a `MemoryAPI` instance via `middleware.register(api)`.

```python
from compliancemas.compliance.middleware import ComplianceMiddleware
from compliancemas.compliance.pii import PIIScanner

middleware = ComplianceMiddleware(PIIScanner(), audit_logger)
middleware.register(memory_api)
```

Current checks:
1. **PII detection** (`_pre_store`): Scans `record.payload` for SSN, EMAIL, PHONE, MRN
   - PII in `shared` scope → `blocked`
   - PII in `private` scope → `allowed` (currently not flagged further)
2. **TTL + RBAC enforcement** (`_pre_retrieve`): Directly queries SQLite to inspect records **without** going through `MemoryAPI.retrieve()` (to avoid infinite recursion). Blocks on expired TTL or RBAC denial for shared records.
3. **PII in share source** (`_pre_share`): Fetches the source record from `_private` store and scans; `blocked` if PII found.

`PIIScanner` (in `compliance/pii.py`) is a pure-Python regex scanner. Key methods:
- `scan(text: str) -> list[PIIMatch]` — returns all matches with type, position, and matched text
- `get_pii_types(text: str) -> list[str]` — returns unique PII type strings
- `has_pii(text: str) -> bool` — returns True if any PII is found

`PIIType` enum values: `SSN`, `EMAIL`, `PHONE`, `MRN`

SSN patterns: `123-45-6789` and `123 45 6789`
Phone patterns: `(404) 555-1234`, `123-456-7890`, `+1-404-555-1234`
MRN patterns: `MRN: 123456`, `MRN-123456`, `MRN=123456`, `medical record number 123456`

### Audit System (`src/compliancemas/audit/`)

Every memory operation is logged via a **tamper-evident hash chain**:

- Entries are appended to a `.jsonl` file (one JSON object per line)
- Each entry contains `prev_hash` (SHA-256 of previous entry) and `curr_hash` (SHA-256 of itself, computed with `curr_hash=""`)
- First entry has `prev_hash = "genesis"`
- A parallel `audit_index` table in SQLite enables fast lookup by `actor`, `action`, `decision`, and `timestamp`

**AuditLogger constructor** requires both paths:
```python
logger = AuditLogger(file_path=Path("audit.jsonl"), db_path=Path("audit.db"))
```

**AuditLogger query methods:**
- `log(entry: AuditEntry) -> None` — appends to JSONL and inserts into SQLite index
- `verify() -> bool` — walks the full chain; returns `False` on any tamper
- `read_entries() -> list[AuditEntry]` — reads all entries from the JSONL file
- `get_by_actor(agent_id: str) -> list[AuditEntry]` — lookup via SQLite index
- `get_by_decision(decision: str) -> list[AuditEntry]` — lookup via SQLite index
- `get_by_action(action: str) -> list[AuditEntry]` — lookup via SQLite index
- `count_by_decision() -> dict[str, int]` — aggregation via SQLite index

`AuditEntry` fields: `op_id`, `timestamp`, `actor`, `action`, `scope`, `record_id`, `target_agent`, `decision`, `reason`, `pii_found`, `prev_hash`, `curr_hash`, `line_number`

Valid `action` values: `store`, `retrieve`, `share`, `delete`, `search`, `forget`
Valid `decision` values: `allowed`, `blocked`, `redacted`

### Database Layer (`src/compliancemas/db/`)

All storage is SQLite. The schema module (`db/schema.py`) exports SQL `CREATE TABLE/INDEX` statements as `Final[str]` constants. `db/connection.py` provides a context-manager `get_connection(path)` and an `init_db(path)` helper.

```python
from compliancemas.db import init_db
conn = init_db(":memory:")  # in-memory DB for experiments
```

Tables:
- `private_memory` — per-agent records
- `shared_memory` — cross-agent records with `access_scope` JSON column
- `user_memory_map` — maps `user_id → record_id` for GDPR "forget user" propagation
- `audit_index` — fast-lookup index for the JSONL audit chain

### Experiment Runner (`experiments/`)

The experiment runner is fully implemented. It uses three modules:

| Module | Key export | Description |
|---|---|---|
| `experiments/run.py` | `app` (Typer CLI) | Loads scenarios, runs executor, writes outputs, verifies audit chain |
| `experiments/executor.py` | `ScenarioExecutor` | Maps benchmark operations to `MemoryAPI` calls; captures actual vs expected decisions |
| `experiments/writer.py` | `write_results()` | Produces `results.json` + `summary.csv` in the output directory |

**Baseline modes** (set via `--baseline`):
- `none` — no compliance enforcement; all operations go through unfiltered
- `rbac` — enforces RBAC access control only (no PII blocking, no TTL)
- `full` — full compliance: PII blocking + RBAC + TTL enforcement (default)

**Key dataclasses** in `experiments/executor.py`:

```python
@dataclass(slots=True)
class OperationResult:
    step: int
    operation: str
    expected: str    # expected_decision from scenario
    actual: str      # actual decision returned
    match: bool
    error: str | None = None

@dataclass(slots=True)
class ScenarioResult:
    scenario_id: str
    name: str
    category: str
    domain: str
    operation_results: list[OperationResult]
    compliance_pass: bool         # True if all operation decisions matched expected
    violations_found: list[str]   # Human-readable violation messages
```

**`write_results()` signature:**
```python
write_results(
    out_dir: Path,
    results: list[ScenarioResult],
    *,
    run_id: str = "week2_001",
    baseline: str = "full",
    timestamp: datetime | None = None,
) -> None
```

Output files produced:
- `results.json` — structured JSON with run metadata and per-scenario per-operation detail
- `summary.csv` — one row per scenario: `scenario_id, name, category, domain, compliance_pass, num_operations, num_passed, num_failed, violations`
- `audit.jsonl` — hash-chained audit log written by `AuditLogger.log()` during execution
- `audit.db` — SQLite index for fast audit queries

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
- **Dataclasses**: use for simple value objects like `OperationContext`, `HookResult`, `OperationResult`, `ScenarioResult`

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
| `sample_scenario_data` | `dict` | Raw scenario dict for constructing Scenario objects |
| `sample_scenario` | `Scenario` | Valid Scenario object |

### Adding New Compliance Checks

1. Add logic to `ComplianceMiddleware._pre_store`, `_pre_retrieve`, or `_pre_share` in `src/compliancemas/compliance/middleware.py`
2. Return `HookResult(decision="blocked", reason="...")` to abort
3. Return `HookResult(decision="redacted", modified_record=...)` to substitute a sanitized record (store only)
4. Return `HookResult(decision="allowed")` to proceed
5. **Avoid calling `memory_api.retrieve()` inside `_pre_retrieve`** — this causes infinite recursion. Use `sqlite3.connect(self.memory_api.db_path)` directly to inspect records.
6. Add corresponding unit tests in `tests/test_compliance/`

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
5. **`AuditLogger` requires TWO paths.** Constructor: `AuditLogger(file_path, db_path)`. Both the `.jsonl` file and the SQLite DB path must be provided. There is no single-argument variant.
6. **`MemoryAPI` requires `audit_logger`.** It is a required (not optional) argument. The audit logger is wired as a post-operation hook automatically via `_wire_audit_logger()`.
7. **Audit logger writes to two places.** Every `AuditLogger.log()` call appends to both the `.jsonl` file and the `audit_index` SQLite table. Tests that verify auditing must check the right one.
8. **`MemoryAPI.store()` returns `str | HookResult`.** A successful store returns the `record_id` string. A blocked store returns `HookResult(decision="blocked", ...)`. Callers must handle both.
9. **Hook execution order matters.** Pre-hooks run in registration order; the first `blocked` result short-circuits. The audit post-hook is always registered first (in `_wire_audit_logger`).
10. **`ComplianceMiddleware._pre_retrieve` bypasses the API.** It uses `sqlite3.connect(self.memory_api.db_path)` directly to avoid infinite recursion when inspecting records for TTL/RBAC enforcement. Never call `memory_api.retrieve()` from inside a pre-retrieve hook.
11. **`expires_at` timezone.** Always use `datetime.now(UTC)` (timezone-aware) for comparisons; ISO strings stored in SQLite are compared via `datetime.fromisoformat()`.
12. **`MemoryRecord.payload` must be non-empty.** The model field is `Field(min_length=1)`. Storing an empty `{}` payload raises a `ValidationError`.
13. **Custom exceptions in `memory/exceptions.py`.** `DuplicateRecordError` is raised on duplicate `record_id` store; `RecordNotFoundError` is raised when the share source is missing.
14. **Scenario `step` integers must be contiguous.** The validator rejects gaps or duplicates; don't assume client code will fill them in.
15. **`runs/` directory is gitignored.** Experiment output (audit logs, results) should never be committed.
16. **mypy is strict.** `disallow_untyped_defs = true` and `warn_return_any = true` are enforced. All public functions need return type annotations.
17. **Experiment runner has legacy middleware adapters.** `experiments/run.py` contains compatibility shims (`_uses_legacy_middleware_hooks`, `_register_legacy_middleware_hooks`) to bridge older `(record, scope)` style hook signatures to the current `OperationContext` interface. Do not remove these.

---

## File-to-Concept Quick Reference

| Concept | Primary File(s) |
|---|---|
| Store/retrieve/share/delete operations | `src/compliancemas/memory/api.py` |
| Hook interfaces (OperationContext, HookResult) | `src/compliancemas/memory/hooks.py` |
| Memory data models (MemoryRecord, MemoryQuery, etc.) | `src/compliancemas/memory/models.py` |
| Custom memory exceptions | `src/compliancemas/memory/exceptions.py` |
| PII scanning | `src/compliancemas/compliance/pii.py` |
| Compliance enforcement hooks | `src/compliancemas/compliance/middleware.py` |
| Audit entry schema | `src/compliancemas/audit/models.py` |
| Audit write + hash chain + query | `src/compliancemas/audit/logger.py` |
| SQLite schema (all tables) | `src/compliancemas/db/schema.py` |
| DB connection helper + init_db | `src/compliancemas/db/connection.py` |
| Scenario executor (ops → MemoryAPI) | `experiments/executor.py` |
| Results writer (JSON + CSV) | `experiments/writer.py` |
| Experiment CLI | `experiments/run.py` |
| Benchmark scenario schema | `bench/schema.py` |
| Scenario validator | `bench/validator.py` |
| Scenario loader | `bench/loader.py` |
| Shared test fixtures | `tests/conftest.py` |
