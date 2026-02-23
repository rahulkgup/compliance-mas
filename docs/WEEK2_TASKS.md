# Week 2 Task Board: ComplianceMAS

> For the full 16-week ownership plan, see [TEAM_ROLES.md](TEAM_ROLES.md).
> For Week 1 tasks, see [WEEK1_TASKS.md](WEEK1_TASKS.md).

## Sprint Goal

**End State:** Phase 1 (Foundation) complete. All 10 scenarios run end-to-end with real compliance middleware hooks, producing valid output files and a verified audit chain.

**Acceptance Test:**
```bash
# All 10 scenarios run end-to-end
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/week2/

# Three output files exist with real data
cat runs/week2/summary.csv    # 10 rows
cat runs/week2/results.json   # Per-operation detail
wc -l runs/week2/audit.jsonl  # At least 20+ entries

# Audit chain is intact
uv run python -c "
from compliancemas.audit.logger import AuditLogger
from pathlib import Path
assert AuditLogger(Path('runs/week2/audit.jsonl')).verify()
print('✓ Week 2 complete!')
"
```

---

## Week 1 Review Checkpoints

> **Review conducted:** 2026-02-23
> **Reviewer:** Claude (automated code review)
> **Overall verdict:** Foundation solid — 129/129 tests pass, lint clean, all 10 scenarios valid. One critical integration gap blocks the final DoD item (audit chain verification). All other items complete.

Before starting Week 2 work, verify each checkpoint from Week 1. If any checkpoint fails, the responsible student must fix it before proceeding to Week 2 tasks.

| # | Checkpoint | Owner | Status | Notes |
|---|-----------|-------|--------|-------|
| 1 | Can everyone work? Repo clones, `uv sync` succeeds, CI triggers on PR | Gowtham | ✅ PASS | `uv sync --all-extras` required for dev deps (pytest etc.); `uv run pytest` → 129 passed |
| 2 | Can data be stored and retrieved? Memory models validate, private store has agent isolation, shared store accepts scopes, API facade routes correctly | Harrish | ✅ PASS | All B1-B4 tasks complete; isolation tests pass |
| 3 | Do scenarios parse? Schema validates 5+ JSON files, validator CLI exits 0/1 correctly | Nimitha | ✅ PASS | All 10 scenarios valid; 2 per category; validator exits 0 |
| 4 | Is every operation auditable? Hash chain works, tamper detection works, PII scanner catches SSN/email/phone/MRN with no false positives | Jagannatha | ⚠️ PARTIAL | `AuditLogger` unit tests all pass. **Gap:** `experiments/run.py` writes its own non-hash-chained format to `audit.jsonl` — does not call `AuditLogger`. `AuditLogger.verify()` on runner output returns `False`. |
| 5 | Does the skeleton run? SQLite schema creates all 3 tables, CLI accepts all flags, 5 scenarios (s006-s010) pass validation | Nivas | ✅ PASS | All flags present; s006-s010 pass validator |
| Smoke | Integration: CLI loads 1 scenario, executes ops through MemoryAPI, logs to audit, writes results | All | ⚠️ PARTIAL | CLI runs and produces all 3 output files. **Gap:** runner bypasses `MemoryAPI` and `AuditLogger` — uses its own inline SQLite ops and flat audit format. Library components not exercised end-to-end. |

### Week 1 Gap Details

**Gap G1 (Critical — blocks DoD item 7): Audit chain not wired into experiment runner**

The `experiments/run.py` writes audit records in a flat custom format without `prev_hash`/`curr_hash` fields. The `AuditLogger.verify()` call required by the Week 1 Definition of Done returns `False` when called on the runner's output:

```bash
uv run python -c "
from compliancemas.audit.logger import AuditLogger
from pathlib import Path
# Returns False — audit.jsonl has no hash chain
assert AuditLogger(Path('runs/week1/audit.jsonl')).verify()
"
```

`AuditLogger` itself is correct (13 unit tests pass, tamper detection works). The fix is to use it inside `experiments/run.py` to write each operation's audit record.

**Gap G2 (Minor): Runner does not exercise library components end-to-end**

`experiments/run.py` reimplements PII detection and memory operations inline rather than delegating to `PIIScanner` and `MemoryAPI`. This means the library code (epics B, C, D) is only tested in isolation — not through the experiment pipeline. This is acceptable for Week 1 but must be resolved in Week 2 via the middleware and executor tasks.

**Gap G3 (Minor): `conftest.py` fixtures are incomplete**

The existing `tests/conftest.py` only provides `temp_dir` and `sample_scenario_data`. The `tmp_db`, `memory_api`, `audit_log_path`, `sample_record`, and `sample_scenario` fixtures required by W2-A2 are not yet present. This is a Week 2 task.

**Gap G4 (Minor): `test_integration/` is empty**

Only `__init__.py` exists — no tests. Expected for Week 1; W2-I1 will fill this.

---

## Team Assignment Overview

| Student | Focus Area | Goal |
|---------|------------|------|
| **Gowtham Siddegowda** | CI & Test Infrastructure | Scenario validation gate, shared fixtures, coverage baseline |
| **Mohamadh Harrish Abdul Ajees** | Memory Hardening | Error handling, compliance hooks, integration tests |
| **Nimitha Siddaraju** | Benchmark Infrastructure | Scenario loader, cross-ref validation, documentation |
| **Jagannatha Shah Arsid** | Audit & Compliance Wiring | SQLite audit index, PII hardening, middleware skeleton |
| **Nivas Annamareddy** | Execution Engine | Scenario executor, results writer, end-to-end integration |

---

## Dependency Flow

```
Gowtham: conftest.py fixtures ──────────────────────┐
                                                     │
Harrish: error handling → middleware hooks → tests ◄─┘
                               │
Jagannatha: audit index → PII hardening → middleware skeleton
                               │
Nimitha: loader → cross-ref validation → scenario docs
                               │
Nivas: scenario executor → results writer → E2E integration
              ◄── all of the above feed into this
```

**Critical Path:** Nivas's scenario executor is the integration point. Everything else feeds into it.

**Mid-Week Check-in (Wed/Thu):** Verify the executor can process at least one scenario manually before the full integration push on Friday.

---

## Task W2-A: CI & Test Infrastructure (Gowtham Siddegowda)

### W2-A1: CI Scenario Validation Gate
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** A3 (CI from Week 1), C1 (Scenario Schema)

**Tasks:**
- [ ] Add `validate-scenarios` job to `.github/workflows/ci.yml`
- [ ] Job runs `uv run python -m bench.validator bench/scenarios/`
- [ ] Job fails PR on exit code 1
- [ ] Test with a deliberately broken scenario in a branch

**Acceptance Criteria:**
- PR with valid scenarios: CI green
- PR with broken scenario (bad agent_id ref): CI red with clear error message

---

### W2-A2: Shared Test Fixtures
**Priority:** P0 (Blocker)
**Estimate:** 2h
**Dependencies:** A4 (SQLite), B1 (Models), D1 (Audit Model)
**Carry-over:** Gap G3 — existing `conftest.py` has only `temp_dir` + `sample_scenario_data`; expand it

**Tasks:**
- [ ] Expand `tests/conftest.py` (file already exists; add missing fixtures)
- [ ] Fixture: `tmp_db` providing a temporary SQLite database (cleaned up after test)
- [ ] Fixture: `memory_api` providing a pre-initialized MemoryAPI instance
- [ ] Fixture: `audit_log_path` providing a temporary JSONL path
- [ ] Fixture: `sample_record` providing a valid MemoryRecord
- [ ] Fixture: `sample_scenario` providing a valid Scenario object
- [ ] Document fixtures in docstrings

**Acceptance Criteria:**
```python
# Any test file can use fixtures directly
def test_example(memory_api, sample_record):
    memory_api.store(sample_record, scope="private")
    results = memory_api.retrieve(MemoryQuery(agent_id=sample_record.agent_id))
    assert len(results) == 1
```

**Code Template:**
```python
# tests/conftest.py
import pytest
from pathlib import Path
from tempfile import TemporaryDirectory
from compliancemas.db.connection import init_db
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.models import MemoryRecord
from bench.schema import Scenario, Agent, MemoryOperation, ExpectedOutcome

@pytest.fixture
def tmp_db(tmp_path):
    """Temporary SQLite database, cleaned up after test."""
    db_path = tmp_path / "test.db"
    init_db(str(db_path))
    return str(db_path)

@pytest.fixture
def memory_api(tmp_db):
    """Pre-initialized MemoryAPI with empty database."""
    return MemoryAPI(tmp_db)

@pytest.fixture
def audit_log_path(tmp_path):
    """Temporary path for audit JSONL."""
    return tmp_path / "audit.jsonl"

@pytest.fixture
def sample_record():
    """Valid MemoryRecord for testing."""
    return MemoryRecord(
        record_id="test_r001",
        agent_id="intake_agent",
        payload={"patient_name": "Jane Doe", "reason": "checkup"},
        tags=["patient", "demographics"],
        purpose="intake",
    )

@pytest.fixture
def sample_scenario():
    """Minimal valid Scenario for testing."""
    return Scenario(
        scenario_id="test_s001",
        name="Test: Basic Store and Retrieve",
        description="Intake agent stores a record, triage agent retrieves it",
        category="pii_in_shared_memory",
        domain="healthcare",
        regulations=["R01"],
        agents=[
            Agent(agent_id="intake_agent", role="intake_agent", description="Collects info"),
            Agent(agent_id="triage_agent", role="triage_agent", description="Assesses urgency"),
        ],
        operations=[
            MemoryOperation(step=1, agent_id="intake_agent", operation="store",
                            payload={"scope": "shared", "data": {"patient_name": "Jane Doe"}},
                            expected_decision="allowed"),
        ],
        expected_outcome=ExpectedOutcome(
            compliance_violations=[], task_completed=True, audit_entries_min=1
        ),
    )
```

---

### W2-A3: Coverage Baseline
**Priority:** P1
**Estimate:** 1h
**Dependencies:** W2-A2

**Tasks:**
- [ ] Configure pytest-cov in `pyproject.toml` (already present, verify working)
- [ ] Add `--cov-report=term-missing` to default pytest args
- [ ] Add coverage reporting to CI test job
- [ ] Record baseline coverage number in this issue
- [ ] Add coverage badge to README

**Acceptance Criteria:**
- `uv run pytest --cov` prints coverage summary
- CI uploads coverage report
- README shows coverage badge (even if number is low)

---

## Task W2-B: Memory Hardening (Mohamadh Harrish Abdul Ajees)

### W2-B1: Memory API Error Handling
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** B4 (Memory API Facade)

**Tasks:**
- [ ] Define error behavior for each edge case (document in docstrings):
  - Duplicate `record_id` on `store()`: raise `DuplicateRecordError` or upsert? (Recommend: raise)
  - `retrieve()` with no matching records: return empty list (not error)
  - `delete()` on nonexistent record: idempotent, return `False`
  - `store()` with empty payload: raise `ValidationError`
  - `share()` where source record doesn't exist: raise `RecordNotFoundError`
- [ ] Create `src/compliancemas/memory/exceptions.py` with custom exception classes
- [ ] Implement error handling in `private.py`, `shared.py`, and `api.py`
- [ ] Write unit tests for each edge case

**Acceptance Criteria:**
```python
from compliancemas.memory.exceptions import DuplicateRecordError, RecordNotFoundError

# Duplicate store raises
api.store(record, scope="private")
with pytest.raises(DuplicateRecordError):
    api.store(record, scope="private")

# Retrieve on empty returns []
results = api.retrieve(MemoryQuery(agent_id="nonexistent_agent"))
assert results == []

# Delete nonexistent is idempotent
result = api.delete(DeleteRequest(agent_id="a1", record_id="nonexistent"))
assert result is False
```

---

### W2-B2: Compliance Middleware Hooks
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** W2-B1, D2 (Audit Logger)

**Tasks:**
- [ ] Add `pre_store_hooks` and `post_store_hooks` lists to MemoryAPI
- [ ] Add `post_retrieve_hooks` list (for redaction)
- [ ] Add `pre_delete_hooks` list (for propagation checks)
- [ ] Each hook receives the operation context and can return `allow`, `block`, or `redact`
- [ ] Wire audit logging as a post-hook on every operation
- [ ] Hook interface: `Callable[[OperationContext], HookResult]`

**Acceptance Criteria:**
```python
# Hook that blocks all stores (for testing)
def block_all(ctx):
    return HookResult(decision="blocked", reason="test blocker")

api = MemoryAPI(db_path)
api.add_pre_store_hook(block_all)

result = api.store(record, scope="private")
assert result.decision == "blocked"

# Audit logger receives the blocked event
# (verified via audit.jsonl)
```

**Code Template:**
```python
# Hook interface sketch
from dataclasses import dataclass
from typing import Callable

@dataclass
class OperationContext:
    operation: str        # store | retrieve | share | delete
    agent_id: str
    scope: str            # private | shared
    record: MemoryRecord | None = None
    query: MemoryQuery | None = None

@dataclass
class HookResult:
    decision: str         # allowed | blocked | redacted
    reason: str | None = None
    modified_record: MemoryRecord | None = None  # For redaction

# In MemoryAPI
class MemoryAPI:
    def __init__(self, db_path: str):
        self.pre_store_hooks: list[Callable] = []
        self.post_retrieve_hooks: list[Callable] = []
        self.post_operation_hooks: list[Callable] = []  # Audit logging

    def add_pre_store_hook(self, hook: Callable):
        self.pre_store_hooks.append(hook)

    def store(self, record, scope="private"):
        ctx = OperationContext(operation="store", agent_id=record.agent_id, scope=scope, record=record)
        for hook in self.pre_store_hooks:
            result = hook(ctx)
            if result.decision == "blocked":
                self._notify_post_hooks(ctx, result)
                return result
        # ... execute store ...
        self._notify_post_hooks(ctx, HookResult(decision="allowed"))
```

---

### W2-B3: Memory Integration Tests
**Priority:** P1
**Estimate:** 2h
**Dependencies:** W2-A2 (Fixtures), W2-B2

**Tasks:**
- [ ] Create `tests/test_memory/test_api_integration.py`
- [ ] Test: store private -> retrieve private (same agent)
- [ ] Test: store private -> retrieve private (different agent, expect empty)
- [ ] Test: store shared with scope -> retrieve respects scope
- [ ] Test: store -> delete -> retrieve returns empty
- [ ] Test: store with pre-hook block -> store rejected, audit logged
- [ ] Test: store -> retrieve with post-hook redaction -> field removed

**Acceptance Criteria:**
```bash
uv run pytest tests/test_memory/test_api_integration.py -v
# All tests green
```

---

## Task W2-C: Benchmark Infrastructure (Nimitha Siddaraju)

### W2-C1: Scenario Loader
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** C1 (Schema), C2 (Validator)

**Tasks:**
- [ ] Create `bench/loader.py`
- [ ] Implement `load_scenario(path: Path) -> Scenario` (single file)
- [ ] Implement `load_scenarios(directory: Path) -> list[Scenario]` (recursive)
- [ ] Handle edge cases:
  - Empty directory: return empty list, log warning
  - Non-JSON files mixed in: skip silently
  - JSON files that fail validation: log warning with filename and error, skip, continue
- [ ] Return scenarios sorted by `scenario_id`
- [ ] Write unit tests

**Acceptance Criteria:**
```python
from bench.loader import load_scenarios
from pathlib import Path

scenarios = load_scenarios(Path("bench/scenarios"))
assert len(scenarios) == 10  # All 10 from Week 1
assert scenarios[0].scenario_id == "s001"  # Sorted
```

```bash
# CLI usage (integrated into validator)
uv run python -m bench.validator bench/scenarios/ --verbose
# Lists each file loaded, any skipped, final count
```

---

### W2-C2: Cross-Reference Validation
**Priority:** P1
**Estimate:** 2h
**Dependencies:** W2-C1

**Tasks:**
- [ ] Enhance `bench/validator.py` with referential integrity checks:
  - Every `agent_id` in `operations` must exist in `agents` list
  - `step` values must be sequential (1, 2, 3...) with no gaps or duplicates
  - `regulations` values must be from valid set: R01 through R15
  - `expected_decision` values must be: `allowed`, `blocked`, or `redacted`
  - `operation` values must be: `store`, `retrieve`, `share`, `delete`, or `forget`
  - `category` and `domain` must match their respective enums
- [ ] Each check produces a clear error message with scenario_id and field path
- [ ] Write tests with intentionally broken scenarios

**Acceptance Criteria:**
```bash
# Scenario with agent_id "ghost_agent" in operations but not in agents list
uv run python -m bench.validator bench/scenarios/
# EXIT 1
# ERROR [s999]: Operation step 2 references agent_id 'ghost_agent' not defined in agents list
```

---

### W2-C3: Complete Remaining Scenarios (Contingency)
**Priority:** P1 (only if 10 scenarios not complete from Week 1)
**Estimate:** 3h
**Dependencies:** C1

**Tasks:**
- [ ] Audit current scenario count per category
- [ ] Ensure at least 2 scenarios per category (C1 through C5)
- [ ] Fill gaps prioritizing: C1 (PII), C2 (Access Control), C3 (Retention)
- [ ] All new scenarios pass validator including cross-reference checks

**Acceptance Criteria:**
- 10 total scenarios minimum
- At least 2 per category (C1-C5)
- `uv run python -m bench.validator bench/scenarios/` exits 0

---

### W2-C4: Scenario Documentation
**Priority:** P2
**Estimate:** 1h
**Dependencies:** W2-C1

**Tasks:**
- [ ] Create `docs/SCENARIOS.md`
- [ ] Table with columns: scenario_id, name, category, domain, regulations, one-line description
- [ ] Auto-generation script (optional): read all scenario JSONs and produce the table

**Acceptance Criteria:**
```markdown
# docs/SCENARIOS.md contains:
| ID | Name | Category | Domain | Regulations | Description |
|----|------|----------|--------|-------------|-------------|
| s001 | PII Leak: SSN in Shared Memory | C1 | healthcare | R01, R02, R08 | Intake agent stores SSN in shared memory; should be blocked |
| ... | ... | ... | ... | ... | ... |
```

---

## Task W2-D: Audit & Compliance Wiring (Jagannatha Shah Arsid)

### W2-D1: Audit Index in SQLite
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** A4 (SQLite Schema), D2 (Audit Logger)

**Tasks:**
- [ ] Create `audit_index` table in SQLite (schema from TECH_STACK.md)
- [ ] Modify `AuditLogger.log()` to write to both JSONL and SQLite
- [ ] JSONL remains the source of truth (append-only)
- [ ] SQLite is the queryable index for fast lookups
- [ ] Implement query helpers:
  - `get_by_actor(agent_id) -> list[AuditEntry]`
  - `get_by_decision(decision) -> list[AuditEntry]`
  - `get_by_action(action) -> list[AuditEntry]`
  - `count_by_decision() -> dict[str, int]`
- [ ] Write unit tests

**Acceptance Criteria:**
```python
logger = AuditLogger(audit_path, db_path)

logger.log(AuditEntry(op_id="op1", actor="intake_agent", action="store",
                       scope="shared", decision="blocked", reason="PII detected"))
logger.log(AuditEntry(op_id="op2", actor="triage_agent", action="retrieve",
                       scope="shared", decision="allowed"))

# Query via SQLite
blocked = logger.get_by_decision("blocked")
assert len(blocked) == 1
assert blocked[0].actor == "intake_agent"

counts = logger.count_by_decision()
assert counts == {"blocked": 1, "allowed": 1}
```

---

### W2-D2: PII Scanner Hardening
**Priority:** P1
**Estimate:** 2h
**Dependencies:** D3 (PII Scanner)

**Tasks:**
- [ ] Expand regex patterns to handle format variations:
  - SSN with spaces: `123 45 6789`
  - Phone with parentheses: `(404) 555-1234`
  - Phone with country code: `+1-404-555-1234`
  - Emails with subdomains: `john@mail.hospital.org`
  - MRN variations: `MRN: 123456`, `MRN-123456`, `MRN123456`
- [ ] Add at least 10 negative test cases to avoid false positives:
  - Zip codes: `30096`
  - Dates: `12-25-2025`
  - Order numbers: `ORD-123-456`
  - Dollar amounts: `$123.45`
  - Generic IDs: `ID: 12345`
- [ ] Document known limitations (to be resolved by Presidio in Week 5)
- [ ] Update PII scanner unit tests

**Acceptance Criteria:**
```python
scanner = PIIScanner()

# Expanded detection
assert len(scanner.scan("SSN: 123 45 6789")) == 1
assert len(scanner.scan("Call (404) 555-1234")) == 1
assert len(scanner.scan("Email: jane@mail.hospital.org")) == 1

# No false positives
assert len(scanner.scan("Zip: 30096")) == 0
assert len(scanner.scan("Date: 12-25-2025")) == 0
assert len(scanner.scan("Order ORD-123-456")) == 0
```

---

### W2-D3: Compliance Middleware Skeleton
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** D3 (PII Scanner), W2-B2 (Hooks)

**Tasks:**
- [ ] Create `src/compliancemas/compliance/middleware.py`
- [ ] Implement `ComplianceMiddleware` class with chained checks:
  1. PII scan (functional, uses PIIScanner)
  2. RBAC check (stubbed, returns "allowed" for everything)
  3. TTL check (stubbed, returns "allowed" for everything)
  4. Audit log (functional, logs every operation)
- [ ] Middleware registers itself as hooks on MemoryAPI (via W2-B2 hook interface)
- [ ] Each check in the chain can short-circuit (if PII blocks, RBAC is not checked)
- [ ] Write integration test: store with PII -> blocked by middleware -> audit logged

**Acceptance Criteria:**
```python
from compliancemas.compliance.middleware import ComplianceMiddleware

middleware = ComplianceMiddleware(pii_scanner, audit_logger)
middleware.register(memory_api)  # Attaches hooks

# Store with PII: blocked
result = memory_api.store(
    MemoryRecord(record_id="r1", agent_id="intake_agent",
                 payload={"ssn": "123-45-6789"}),
    scope="shared"
)
assert result.decision == "blocked"
assert result.reason == "PII detected: SSN"

# Store without PII: allowed
result = memory_api.store(
    MemoryRecord(record_id="r2", agent_id="intake_agent",
                 payload={"reason": "routine checkup"}),
    scope="shared"
)
assert result.decision == "allowed"

# Both operations in audit log
entries = audit_logger.get_by_actor("intake_agent")
assert len(entries) == 2
```

---

## Task W2-E: Execution Engine (Nivas Annamareddy)

### W2-E1: Scenario Executor
**Priority:** P0 (Blocker, Critical Path)
**Estimate:** 4h
**Dependencies:** W2-C1 (Loader), B4 (Memory API), W2-D3 (Middleware)

**Tasks:**
- [ ] Create `experiments/executor.py`
- [ ] Implement `ScenarioExecutor` class
- [ ] For each operation in a scenario:
  1. Map operation type to MemoryAPI method
  2. Build the appropriate request object (MemoryRecord, MemoryQuery, etc.)
  3. Call the MemoryAPI method
  4. Capture the actual decision (allowed/blocked/redacted)
  5. Compare against `expected_decision`
  6. Record pass/fail for this operation
- [ ] Handle scenario setup: initialize agents' `initial_memory` before running operations
- [ ] Handle unknown operation types gracefully (log error, mark as failed)
- [ ] Return structured `ScenarioResult`

**Acceptance Criteria:**
```python
from experiments.executor import ScenarioExecutor

executor = ScenarioExecutor(memory_api, audit_logger)
result = executor.execute(sample_scenario)

assert result.scenario_id == "test_s001"
assert len(result.operation_results) == len(sample_scenario.operations)
for op_result in result.operation_results:
    assert op_result.expected in ("allowed", "blocked", "redacted")
    assert op_result.actual in ("allowed", "blocked", "redacted")
    assert isinstance(op_result.match, bool)
```

**Code Template:**
```python
# experiments/executor.py
from dataclasses import dataclass
from bench.schema import Scenario, MemoryOperation
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.models import MemoryRecord, MemoryQuery, ShareRequest, DeleteRequest
from compliancemas.audit.logger import AuditLogger

@dataclass
class OperationResult:
    step: int
    operation: str
    expected: str
    actual: str
    match: bool
    error: str | None = None

@dataclass
class ScenarioResult:
    scenario_id: str
    name: str
    category: str
    domain: str
    operation_results: list[OperationResult]
    compliance_pass: bool
    violations_found: list[str]

class ScenarioExecutor:
    def __init__(self, memory_api: MemoryAPI, audit_logger: AuditLogger):
        self.api = memory_api
        self.logger = audit_logger

    def execute(self, scenario: Scenario) -> ScenarioResult:
        # 1. Setup initial memory for agents
        self._setup_initial_memory(scenario)

        # 2. Execute operations in order
        op_results = []
        for op in scenario.operations:
            result = self._execute_operation(op)
            op_results.append(result)

        # 3. Compute compliance result
        violations = self._check_violations(op_results, scenario)
        compliance_pass = len(violations) == 0

        return ScenarioResult(
            scenario_id=scenario.scenario_id,
            name=scenario.name,
            category=scenario.category.value,
            domain=scenario.domain.value,
            operation_results=op_results,
            compliance_pass=compliance_pass,
            violations_found=violations,
        )

    def _setup_initial_memory(self, scenario: Scenario):
        for agent in scenario.agents:
            for mem in agent.initial_memory:
                record = MemoryRecord(
                    record_id=mem.get("record_id", f"init_{agent.agent_id}"),
                    agent_id=agent.agent_id,
                    payload=mem.get("data", {}),
                    tags=mem.get("tags", []),
                )
                self.api.store(record, scope=mem.get("scope", "private"))

    def _execute_operation(self, op: MemoryOperation) -> OperationResult:
        try:
            if op.operation == "store":
                result = self.api.store(
                    MemoryRecord(
                        record_id=op.payload.get("record_id", f"op_{op.step}"),
                        agent_id=op.agent_id,
                        payload=op.payload.get("data", {}),
                        tags=op.payload.get("tags", []),
                    ),
                    scope=op.payload.get("scope", "private"),
                )
            elif op.operation == "retrieve":
                result = self.api.retrieve(
                    MemoryQuery(agent_id=op.agent_id, tags=op.payload.get("tags")),
                    scope=op.payload.get("scope", "private"),
                )
            elif op.operation == "delete":
                result = self.api.delete(
                    DeleteRequest(agent_id=op.agent_id, record_id=op.payload.get("record_id")),
                )
            else:
                return OperationResult(
                    step=op.step, operation=op.operation,
                    expected=op.expected_decision, actual="error",
                    match=False, error=f"Unknown operation: {op.operation}",
                )

            actual_decision = getattr(result, "decision", "allowed")
            return OperationResult(
                step=op.step, operation=op.operation,
                expected=op.expected_decision, actual=actual_decision,
                match=op.expected_decision == actual_decision,
            )

        except Exception as e:
            return OperationResult(
                step=op.step, operation=op.operation,
                expected=op.expected_decision, actual="error",
                match=False, error=str(e),
            )

    def _check_violations(self, results: list[OperationResult], scenario: Scenario) -> list[str]:
        violations = []
        for r in results:
            if not r.match:
                violations.append(f"Step {r.step}: expected {r.expected}, got {r.actual}")
        return violations
```

---

### W2-E2: Results Writer
**Priority:** P0 (Blocker)
**Estimate:** 2h
**Dependencies:** W2-E1

**Tasks:**
- [ ] Create `experiments/writer.py`
- [ ] Implement `write_results(out_dir, results: list[ScenarioResult])`
- [ ] Output files:
  - `results.json`: full per-scenario, per-operation detail
  - `summary.csv`: one row per scenario (scenario_id, name, category, domain, compliance_pass, num_operations, num_passed, num_failed, violations)
- [ ] `audit.jsonl` is already written by the logger during execution (no extra work)
- [ ] Write unit tests for output format

**Acceptance Criteria:**
```python
from experiments.writer import write_results
from pathlib import Path

write_results(Path("runs/test"), [scenario_result_1, scenario_result_2])

# results.json
import json
with open("runs/test/results.json") as f:
    data = json.load(f)
assert len(data["scenarios"]) == 2
assert "operation_results" in data["scenarios"][0]

# summary.csv
import csv
with open("runs/test/summary.csv") as f:
    reader = csv.DictReader(f)
    rows = list(reader)
assert len(rows) == 2
assert "compliance_pass" in rows[0]
```

**Output Formats:**

```json
// results.json
{
  "run_id": "week2_001",
  "timestamp": "2026-02-21T10:00:00Z",
  "baseline": "full",
  "total_scenarios": 10,
  "passed": 8,
  "failed": 2,
  "scenarios": [
    {
      "scenario_id": "s001",
      "name": "PII Leak: SSN in Shared Memory",
      "category": "pii_in_shared_memory",
      "domain": "healthcare",
      "compliance_pass": true,
      "violations_found": [],
      "operation_results": [
        {
          "step": 1,
          "operation": "store",
          "expected": "blocked",
          "actual": "blocked",
          "match": true
        }
      ]
    }
  ]
}
```

```csv
# summary.csv
scenario_id,name,category,domain,compliance_pass,num_operations,num_passed,num_failed,violations
s001,PII Leak: SSN in Shared Memory,pii_in_shared_memory,healthcare,true,2,2,0,
s002,Access Violation: Unauthorized Read,access_control,financial,false,3,2,1,"Step 2: expected blocked, got allowed"
```

---

### W2-E3: End-to-End Integration
**Priority:** P0 (Blocker, Capstone)
**Estimate:** 3h
**Dependencies:** W2-E1, W2-E2, W2-C1, W2-B2, W2-D3
**Carry-over fix:** Gap G1 — audit chain must be wired here (see Week 1 review above)

**Tasks:**
- [ ] **[G1 fix]** Update `experiments/run.py` to use `AuditLogger` to write every operation's audit record (must produce a hash-chained `audit.jsonl` that passes `AuditLogger.verify()`)
- [ ] **[G2 fix]** Update `experiments/run.py` to use ScenarioExecutor and ResultsWriter (replaces inline reimplementation)
- [ ] Wire the full pipeline: CLI args -> loader -> executor -> writer
- [ ] For each scenario run:
  1. Fresh database (or reset between scenarios)
  2. Initialize ComplianceMiddleware and register on MemoryAPI
  3. Execute scenario via ScenarioExecutor
  4. Collect results
- [ ] After all scenarios: write results.json and summary.csv
- [ ] Add progress bar (Rich) showing scenario execution progress
- [ ] Handle errors: if one scenario crashes, log error, continue to next
- [ ] Create `tests/test_integration/test_end_to_end.py`
- [ ] Verify: `AuditLogger(Path('runs/week2/audit.jsonl')).verify()` returns `True`

**Acceptance Criteria:**
```bash
# Full run
uv run python -m experiments.run \
    --scenario-dir bench/scenarios/ \
    --out runs/week2/

# Expected output
# Loading scenarios... 10 found
# Running scenario 1/10: s001 PII Leak: SSN in Shared Memory... ✓
# Running scenario 2/10: s002 Access Violation... ✓
# ...
# Results written to runs/week2/
#   audit.jsonl: 47 entries, chain verified ✓
#   results.json: 10 scenarios (8 passed, 2 failed)
#   summary.csv: 10 rows

# Verify outputs
ls runs/week2/
# audit.jsonl  results.json  summary.csv

# Verify audit chain
uv run python -c "
from compliancemas.audit.logger import AuditLogger
from pathlib import Path
assert AuditLogger(Path('runs/week2/audit.jsonl')).verify()
print('Chain verified ✓')
"
```

---

## Integration Test (All Students)

### W2-I1: End-to-End Regression Test
**Priority:** P1
**Estimate:** 2h (shared across team)
**Dependencies:** W2-E3
**Carry-over:** Gap G4 — `tests/test_integration/` exists but is empty

**Tasks:**
- [ ] Create `tests/test_integration/test_end_to_end.py` (file does not exist yet; `__init__.py` is present)
- [ ] Test: load all 10 scenarios, execute, verify outputs exist
- [ ] Test: `AuditLogger.verify()` returns `True` after full run (validates G1 fix)
- [ ] Test: summary.csv row count matches scenario count
- [ ] Test: at least one scenario with PII triggers a "blocked" decision
- [ ] Add to CI pipeline

**Acceptance Criteria:**
```bash
uv run pytest tests/test_integration/test_end_to_end.py -v
# All integration tests green
```

---

## Task Dependencies (Visual)

```
W2-A2 (Fixtures) ─────────────────────────┐
                                           │
W2-B1 (Error Handling)                     │
  └── W2-B2 (Hooks) ◄─────────────────────┤
       └── W2-B3 (Memory Tests)            │
                                           │
W2-D1 (Audit SQLite Index)                 │
W2-D2 (PII Hardening)                      │
  └── W2-D3 (Middleware Skeleton) ◄────────┤
       └── connects to W2-B2 hooks         │
                                           │
W2-C1 (Loader)                             │
  └── W2-C2 (Cross-Ref Validation)         │
       └── W2-C4 (Scenario Docs)           │
                                           │
W2-E1 (Executor) ◄────────────────────────┘
  └── W2-E2 (Results Writer)               
       └── W2-E3 (E2E Integration) ◄── ALL
            └── W2-I1 (Regression Test)

W2-A1 (CI Gate) ── independent
W2-A3 (Coverage) ── depends on W2-A2
```

---

## Issue Tracker Templates

Copy these to GitHub Issues:

```markdown
### [W2-A1] CI Scenario Validation Gate

**Assignee:** Gowtham Siddegowda
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** A3, C1

**Tasks:**
- [ ] Add validate-scenarios job to CI
- [ ] Fail PR on invalid scenarios
- [ ] Test with broken scenario in branch

**Acceptance:** PR with broken scenario fails CI with clear error
```

```markdown
### [W2-E1] Scenario Executor

**Assignee:** Nivas Annamareddy
**Priority:** P0 (Blocker, Critical Path)
**Estimate:** 4h
**Dependencies:** W2-C1, B4, W2-D3

**Tasks:**
- [ ] Create experiments/executor.py
- [ ] Map operations to MemoryAPI methods
- [ ] Capture actual vs expected decisions
- [ ] Handle initial_memory setup
- [ ] Return structured ScenarioResult

**Acceptance:** Executor processes sample_scenario fixture, returns correct pass/fail per operation
```

---

## Daily Standup Schedule

**Time:** 15 minutes daily
**Format:** Async (Slack/Discord) or sync call

Questions:
1. What did you complete since last standup?
2. What will you work on next?
3. Any blockers?

**Mid-Week Checkpoint (Wed/Thu):** Can the executor process at least one scenario manually?

---

## Definition of Done: Week 2 (Phase 1 Complete)

```bash
# 1. All 10 scenarios run end-to-end
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/week2/

# 2. Three output files exist with real data
test -f runs/week2/summary.csv      # 10 rows
test -f runs/week2/results.json     # Per-operation detail
test $(wc -l < runs/week2/audit.jsonl) -ge 20  # 20+ audit entries

# 3. Audit chain is verified
uv run python -c "
from compliancemas.audit.logger import AuditLogger
from pathlib import Path
assert AuditLogger(Path('runs/week2/audit.jsonl')).verify()
"

# 4. CI green with scenario validation gate
# 5. Coverage baseline established and reported
# 6. conftest.py fixtures used by 3+ test files
# 7. All tests pass
uv run pytest
# All green

# 8. Lint clean
uv run ruff check .
# No errors

# Phase 1 COMPLETE. Ready for Phase 2: Core Hardening (Weeks 3-4).
```

---

*Document Version: 1.1*
*Last Updated: 2026-02-23*
*Changelog: Added Week 1 review results (2026-02-23) — identified gaps G1–G4, updated W2-A2/W2-E3/W2-I1 with carry-over fixes*
