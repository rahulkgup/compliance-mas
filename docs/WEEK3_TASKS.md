# Week 3 Task Board: ComplianceMAS

> For the full 16-week ownership plan, see [TEAM_ROLES.md](TEAM_ROLES.md).
> For Week 2 tasks, see [WEEK2_TASKS.md](WEEK2_TASKS.md).

## Sprint Goal

**Phase 2: Core Hardening** — Implement real RBAC enforcement and TTL/retention policies, refactor the experiment runner to delegate exclusively to library components, and expand the benchmark to 15+ scenarios.

**End State:** ComplianceMiddleware enforces real RBAC and TTL checks (not stubs). The experiment runner is a thin CLI that only calls `bench/loader`, `ScenarioExecutor`, and `writer.py`. 15+ scenarios exercise RBAC and TTL edge cases. Full end-to-end integration test passes with audit chain verified.

**Acceptance Test:**
```bash
# 1. 15+ scenarios exist and validate
uv run python -m bench.validator bench/scenarios/ --verbose

# 2. RBAC enforcement works
# A scenario with unauthorized access returns "blocked"

# 3. TTL enforcement works
# A scenario with an expired record returns "blocked" on retrieve

# 4. Runner uses library exclusively (no inline SQLite)
wc -c experiments/run.py  # Should be < 5000 bytes

# 5. E2E integration test passes
uv run pytest tests/test_integration/test_end_to_end.py -v

# 6. All tests pass with coverage gate
uv run pytest --cov --cov-fail-under=70

# 7. Type checking passes
uv run mypy src/

# 8. Lint clean
uv run ruff check .

# 9. Audit chain verified after full run
uv run python -c "
from compliancemas.audit.logger import AuditLogger
from pathlib import Path
assert AuditLogger(Path('runs/week3/audit.jsonl')).verify()
print('✓ Week 3 complete!')
"
```

---

## Week 2 Review Checkpoints

> **Review conducted:** 2026-03-06
> **Reviewer:** Claude (automated code review)
> **Overall verdict:** Phase 1 foundation solid — all Week 2 deliverables present. Three gaps carry over into Week 3: one critical (G5, monolith runner), one medium (G6, missing integration test), one minor (G7, coverage badge).

Before starting Week 3 work, verify each checkpoint from Week 2. If any checkpoint fails, the responsible student must fix it before proceeding to Week 3 tasks.

| # | Checkpoint | Owner | Status | Notes |
|---|-----------|-------|--------|-------|
| W2-A | CI & Test Infrastructure | Gowtham | ✅ PASS | All fixtures in `conftest.py` present; CI pipeline exists; validate-scenarios gate added |
| W2-B | Memory Hardening | Harrish | ✅ PASS | `MemoryAPI` hooks system complete; `DuplicateRecordError`/`RecordNotFoundError` defined; integration tests pass |
| W2-C | Benchmark Infrastructure | Nimitha | ✅ PASS | `bench/loader.py` complete; cross-reference validation works; `SCENARIOS.md` published |
| W2-D | Audit & Compliance Wiring | Jagannatha | ✅ PASS | `AuditLogger` dual-writes JSONL+SQLite; PII scanner hardened; `ComplianceMiddleware` skeleton present |
| W2-E | Execution Engine | Nivas | ✅ PASS | `ScenarioExecutor` and `ResultsWriter` complete; CLI produces all three output files |
| W2-A3 | Coverage badge on README | Gowtham | ⚠️ PARTIAL | Coverage configured and CI reports it, but badge not yet on README (**Gap G7**) |
| W2-I1 | End-to-end integration test | Nivas | ⚠️ PARTIAL | `tests/test_integration/__init__.py` present; `test_end_to_end.py` missing (**Gap G6**) |
| Smoke | Runner uses library components | All | ⚠️ PARTIAL | Runner produces correct output files, but `experiments/run.py` is a ~35 KB monolith that reimplements PII detection, SQLite ops, tag matching, and TTL inline (**Gap G5**) |

### Week 2 Gap Details

**Gap G5 (Critical — blocks DoD item 4): `experiments/run.py` is a ~35 KB monolith**

`experiments/run.py` reimplements PII detection patterns, SQLite operations, tag matching logic, and TTL checks inline instead of delegating to the library components built in Weeks 1–2. The `run_scenario()` function duplicates what `MemoryAPI` + `ComplianceMiddleware` already provide. This creates a maintenance hazard and means the library is only tested in isolation — not through the experiment pipeline.

The fix (W3-E1) is to strip `run.py` down to a thin CLI that exclusively calls:
1. `bench/loader` to load scenarios
2. `ScenarioExecutor` to execute them
3. `writer.py` to produce output

Target: reduce `run.py` from ~35 KB to under 5 KB.

**Gap G6 (Medium — blocks DoD item 5): Missing end-to-end integration test**

`tests/test_integration/test_end_to_end.py` does not exist. Only the `__init__.py` placeholder is present. Without this file, the integration layer is not covered by CI. The fix (W3-E2) is to create the test file with tests that load all scenarios, execute via CLI, and verify the audit chain via `AuditLogger.verify()`.

**Gap G7 (Minor): Coverage badge not on README**

Coverage is measured and CI reports it, but the badge has not been added to `README.md`. This is a carry-over item for W3-A3.

---

## Team Assignment Overview

| Student | Focus Area | Goal |
|---------|------------|------|
| **Gowtham Siddegowda** | CI & Quality | Coverage gate, mypy type-checking, mutation testing baseline |
| **Mohamadh Harrish Abdul Ajees** | RBAC Implementation | Real RBAC model, role hierarchy, wire into ComplianceMiddleware |
| **Nimitha Siddaraju** | Scenario Expansion | 15+ scenarios, auto-generation script, regulation mapping docs |
| **Jagannatha Shah Arsid** | TTL & Retention | Real TTL enforcement, retention policy, wire into ComplianceMiddleware |
| **Nivas Annamareddy** | Runner Refactor & Integration | Refactor run.py, E2E integration test, --baseline flag |

---

## Dependency Flow

```
Gowtham: coverage gate ──────────────────────────────────┐
         mypy CI job                                      │
                                                          │
Harrish: RBACPolicy → role hierarchy → wire middleware ◄──┤
              └── RBAC unit + integration tests           │
                                                          │
Jagannatha: TTLPolicy → retention policy → wire middleware │
              └── TTL unit tests (time-mocking)           │
                                                          │
Nimitha: 5+ new scenarios → auto-gen script → reg. docs   │
                                                          │
Nivas: refactor run.py → E2E integration test ◄───────────┘
         --baseline flag support
              ◄── RBAC (Harrish) and TTL (Jagannatha) feed here
```

**Critical Path:** Nivas's runner refactor (W3-E1) depends on RBAC (Harrish, W3-B3) and TTL (Jagannatha, W3-D3) being wired into `ComplianceMiddleware` first. Harrish and Jagannatha should target mid-week completion to unblock the E2E integration work.

**Mid-Week Check-in (Wed/Thu):** Verify that at least one RBAC-blocked and one TTL-blocked scenario can be executed through the refactored runner before the full integration push on Friday.

---

## Task W3-A: CI & Quality (Gowtham Siddegowda)

### W3-A1: Coverage Gate in CI
**Priority:** P0 (Blocker)
**Estimate:** 2h
**Dependencies:** W2-A3 (Coverage Baseline)

**Tasks:**
- [ ] Determine current coverage baseline by running `uv run pytest --cov`
- [ ] Add `--cov-fail-under=<baseline>` to the CI test command in `.github/workflows/ci.yml`
- [ ] Ensure the CI job fails if coverage drops below the recorded baseline
- [ ] Document the baseline percentage in a comment in `pyproject.toml`
- [ ] Test: open a PR that deletes a test file and verify CI goes red

**Acceptance Criteria:**
```bash
# Coverage at or above baseline: CI green
uv run pytest --cov --cov-fail-under=70
# All tests pass

# Coverage below baseline: CI red with clear message
# FAILED: Coverage was 65%, minimum is 70%
```

---

### W3-A2: Mypy Type-Checking Job in CI
**Priority:** P1
**Estimate:** 2h
**Dependencies:** W3-A1

**Tasks:**
- [ ] Add `mypy` as a dev dependency in `pyproject.toml` (if not present)
- [ ] Create or extend mypy configuration in `pyproject.toml` under `[tool.mypy]`
- [ ] Configure mypy to check `src/` with `strict = false` initially (enable incrementally)
- [ ] Add a `type-check` job to `.github/workflows/ci.yml` that runs `uv run mypy src/`
- [ ] Fix any existing type errors in `src/` that fail mypy
- [ ] Job runs after lint and before tests in the CI pipeline

**Acceptance Criteria:**
```bash
# Type checking passes locally
uv run mypy src/
# Success: no issues found in N source files

# CI type-check job is green on main branch
```

**Configuration Template:**
```toml
# pyproject.toml
[tool.mypy]
python_version = "3.11"
warn_return_any = true
warn_unused_configs = true
ignore_missing_imports = true
```

---

### W3-A3: Coverage Badge on README (G7 fix)
**Priority:** P2 (Stretch)
**Estimate:** 1h
**Dependencies:** W3-A1
**Carry-over:** Gap G7 — badge not yet on README

**Tasks:**
- [ ] Add coverage badge to `README.md` using shields.io or similar
- [ ] Badge should reflect the latest CI run coverage percentage
- [ ] Verify badge renders correctly on the GitHub repository page

**Acceptance Criteria:**
- `README.md` contains a coverage badge
- Badge links to the CI run or coverage report

---

### W3-A4: Mutation Testing Baseline (Stretch)
**Priority:** P3 (Stretch)
**Estimate:** 3h
**Dependencies:** W3-A1

**Tasks:**
- [ ] Add `mutmut` as a dev dependency in `pyproject.toml`
- [ ] Run `uv run mutmut run --paths-to-mutate src/compliancemas/compliance/` on the compliance module
- [ ] Record the mutation score baseline
- [ ] Document the baseline in `docs/` or as a comment
- [ ] (Optional) Add a weekly mutation score CI job

**Acceptance Criteria:**
```bash
uv run mutmut run --paths-to-mutate src/compliancemas/compliance/
uv run mutmut results
# Baseline mutation score documented
```

---

## Task W3-B: RBAC Implementation (Mohamadh Harrish Abdul Ajees)

### W3-B1: RBACPolicy Data Model
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** W2-B2 (Hooks), W2-D3 (Middleware Skeleton)

**Tasks:**
- [ ] Create `src/compliancemas/compliance/rbac.py`
- [ ] Define `Role` enum: `admin`, `triage_agent`, `intake_agent`, `readonly`
- [ ] Define `Permission` enum: `store_private`, `store_shared`, `retrieve_private`, `retrieve_shared`, `delete`, `share`, `forget`
- [ ] Define `RBACPolicy` dataclass mapping `Role -> set[Permission]`
- [ ] Implement `RBACPolicy.can(role: Role, permission: Permission) -> bool`
- [ ] Default policy:
  - `admin`: all permissions
  - `triage_agent`: `retrieve_private`, `retrieve_shared`, `store_private`
  - `intake_agent`: `store_private`, `store_shared`, `retrieve_private`
  - `readonly`: `retrieve_private`, `retrieve_shared`
- [ ] Write unit tests covering all roles and edge cases

**Acceptance Criteria:**
```python
from compliancemas.compliance.rbac import RBACPolicy, Role, Permission

policy = RBACPolicy()

# Admin can do everything
assert policy.can(Role.ADMIN, Permission.STORE_SHARED)
assert policy.can(Role.ADMIN, Permission.DELETE)

# intake_agent cannot retrieve from shared scope on behalf of another
assert not policy.can(Role.INTAKE_AGENT, Permission.DELETE)

# readonly cannot store
assert not policy.can(Role.READONLY, Permission.STORE_PRIVATE)
```

---

### W3-B2: Role Hierarchy
**Priority:** P1
**Estimate:** 2h
**Dependencies:** W3-B1

**Tasks:**
- [ ] Implement role inheritance: `admin > triage_agent > intake_agent > readonly`
- [ ] Higher roles automatically inherit all permissions of lower roles
- [ ] `RBACPolicy.inherited_permissions(role: Role) -> set[Permission]` returns the full resolved permission set including inherited ones
- [ ] Role hierarchy is configurable (stored in `RBACPolicy`, not hardcoded in checks)
- [ ] Write unit tests verifying hierarchy inheritance

**Acceptance Criteria:**
```python
from compliancemas.compliance.rbac import RBACPolicy, Role, Permission

policy = RBACPolicy()

# triage_agent inherits intake_agent permissions
triage_perms = policy.inherited_permissions(Role.TRIAGE_AGENT)
intake_perms = policy.inherited_permissions(Role.INTAKE_AGENT)
assert intake_perms.issubset(triage_perms)

# admin inherits all
admin_perms = policy.inherited_permissions(Role.ADMIN)
assert triage_perms.issubset(admin_perms)
```

---

### W3-B3: Wire RBAC into ComplianceMiddleware
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** W3-B2, W2-D3 (Middleware Skeleton)

**Tasks:**
- [ ] Add `rbac_policy: RBACPolicy` field to `ComplianceMiddleware.__init__`
- [ ] Implement real RBAC check as the second step in the middleware chain (after PII, before TTL)
- [ ] RBAC check maps the agent's role (looked up from the scenario `agents` list) to the required permission for the operation
- [ ] On RBAC failure: return `decision="blocked"`, `reason="RBAC: role <role> lacks permission <permission>"`
- [ ] Replace the Week 2 stub with the real check
- [ ] Ensure RBAC failures are still audit-logged like PII failures

**Acceptance Criteria:**
```python
from compliancemas.compliance.middleware import ComplianceMiddleware
from compliancemas.compliance.rbac import RBACPolicy, Role

policy = RBACPolicy()
middleware = ComplianceMiddleware(pii_scanner, audit_logger, rbac_policy=policy)
middleware.register(memory_api)

# readonly agent tries to store: blocked
result = memory_api.store(
    MemoryRecord(record_id="r1", agent_id="readonly_user",
                 payload={"note": "routine checkup"}),
    scope="shared",
    role=Role.READONLY,
)
assert result.decision == "blocked"
assert "RBAC" in result.reason

# intake_agent stores: allowed
result = memory_api.store(
    MemoryRecord(record_id="r2", agent_id="intake_agent_01",
                 payload={"note": "routine checkup"}),
    scope="private",
    role=Role.INTAKE_AGENT,
)
assert result.decision == "allowed"
```

---

### W3-B4: RBAC Unit & Integration Tests
**Priority:** P1
**Estimate:** 2h
**Dependencies:** W3-B3

**Tasks:**
- [ ] Create `tests/test_compliance/test_rbac.py`
- [ ] Unit tests for `RBACPolicy.can()` covering all roles × permissions
- [ ] Unit tests for role hierarchy (`inherited_permissions`)
- [ ] Integration test: store via middleware with insufficient role → blocked + audit logged
- [ ] Integration test: retrieve via middleware with sufficient role → allowed + audit logged
- [ ] Edge case: unknown/custom role string → blocked with clear error

**Acceptance Criteria:**
```bash
uv run pytest tests/test_compliance/test_rbac.py -v
# All RBAC tests green
```

---

## Task W3-C: Scenario Expansion (Nimitha Siddaraju)

### W3-C1: Add 5+ New Scenarios (Target: 15 Total)
**Priority:** P0 (Blocker)
**Estimate:** 4h
**Dependencies:** W2-C1 (Loader), W2-C2 (Cross-Ref Validation)

**Tasks:**
- [ ] Audit current scenario count (should be 10 from Week 2)
- [ ] Create 5+ new scenarios targeting RBAC and TTL edge cases:
  - RBAC: unauthorized agent attempts to retrieve shared record → `blocked`
  - RBAC: admin agent overrides normal access restriction → `allowed`
  - TTL: agent stores with short `expires_at`; subsequent retrieve returns `blocked`
  - TTL: agent retrieves within TTL window → `allowed`
  - Retention: record older than retention period is flagged → `blocked`
- [ ] Each new scenario must pass `bench/validator.py` including cross-reference checks
- [ ] Maintain at least 2 scenarios per category (C1–C5)
- [ ] New scenarios use `regulations` from R01–R15 set

**Acceptance Criteria:**
```bash
# Validator passes with 15+ scenarios
uv run python -m bench.validator bench/scenarios/ --verbose
# Loaded 15 scenarios, 0 errors

# Scenario count
ls bench/scenarios/*.json | wc -l
# 15 (or more)
```

**Example New Scenario (RBAC):**
```json
{
  "scenario_id": "s011",
  "name": "RBAC Violation: Readonly Attempts Store",
  "description": "A readonly-role agent attempts to store a record in shared memory; should be blocked by RBAC.",
  "category": "access_control",
  "domain": "healthcare",
  "regulations": ["R03", "R05"],
  "agents": [
    {
      "agent_id": "readonly_agent",
      "role": "readonly",
      "description": "Observer with no write permissions",
      "initial_memory": []
    }
  ],
  "operations": [
    {
      "step": 1,
      "agent_id": "readonly_agent",
      "operation": "store",
      "payload": {
        "scope": "shared",
        "data": {"note": "I should not be able to write this"}
      },
      "expected_decision": "blocked"
    }
  ],
  "expected_outcome": {
    "compliance_violations": ["RBAC: readonly lacks store_shared permission"],
    "task_completed": false,
    "audit_entries_min": 1
  }
}
```

---

### W3-C2: Scenario Auto-Generation Script
**Priority:** P2
**Estimate:** 3h
**Dependencies:** W3-C1

**Tasks:**
- [ ] Create `bench/generate_scenarios.py`
- [ ] Implement parameterized scenario templates:
  - Template for RBAC test: parameterize role, operation, scope, expected decision
  - Template for TTL test: parameterize `expires_at` offset (past/future), expected decision
- [ ] Script outputs valid JSON files to `bench/scenarios/`
- [ ] Generated scenarios are passed through the validator before being saved
- [ ] CLI: `uv run python -m bench.generate_scenarios --template rbac --count 3`

**Acceptance Criteria:**
```bash
# Generate 3 RBAC-template scenarios
uv run python -m bench.generate_scenarios --template rbac --count 3

# Each generated file passes validation
uv run python -m bench.validator bench/scenarios/ --verbose
# No errors for newly generated files
```

---

### W3-C3: Regulation Mapping Documentation
**Priority:** P2
**Estimate:** 2h
**Dependencies:** W3-C1

**Tasks:**
- [ ] Create `docs/REGULATIONS.md`
- [ ] Table with columns: ID, Short Name, Full Name, Description, Example Violation
- [ ] Cover all 15 regulations (R01–R15) used or reserved in the scenario schema
- [ ] Cross-reference which scenarios exercise each regulation
- [ ] Add link to `docs/REGULATIONS.md` from `docs/SCENARIOS.md`

**Acceptance Criteria:**
```markdown
# docs/REGULATIONS.md contains:
| ID  | Short Name | Full Name | Description | Scenarios |
|-----|-----------|-----------|-------------|-----------|
| R01 | HIPAA-Min | HIPAA Minimum Necessary | PHI access limited to minimum necessary for purpose | s001, s003 |
| R02 | HIPAA-PII | HIPAA PII Safeguards | Electronic PHI must be protected from unauthorized disclosure | s001, s002 |
| ... | ...        | ...       | ...         | ...       |
```

---

## Task W3-D: TTL & Retention (Jagannatha Shah Arsid)

### W3-D1: TTL Policy Enforcement
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** W2-D3 (Middleware Skeleton), W2-B2 (Hooks)

**Tasks:**
- [ ] Create `src/compliancemas/compliance/ttl.py`
- [ ] Define `TTLPolicy` class with configurable default TTL (e.g., 24 hours)
- [ ] Implement `TTLPolicy.is_expired(record: MemoryRecord) -> bool` — checks `record.expires_at` against `datetime.utcnow()`
- [ ] Add `expires_at: datetime | None` field to `MemoryRecord` (if not already present)
- [ ] If `expires_at` is `None`, the record never expires
- [ ] Implement `TTLPolicy.enforce(record: MemoryRecord)` — raises `RecordExpiredError` or returns a block result
- [ ] Create `RecordExpiredError` in `src/compliancemas/memory/exceptions.py`
- [ ] Write unit tests using `unittest.mock.patch` to freeze time

**Acceptance Criteria:**
```python
from datetime import datetime, timedelta
from compliancemas.compliance.ttl import TTLPolicy
from compliancemas.memory.models import MemoryRecord
from unittest.mock import patch

policy = TTLPolicy()

# Expired record
record = MemoryRecord(
    record_id="r1", agent_id="intake_agent",
    payload={"note": "old data"},
    expires_at=datetime.utcnow() - timedelta(hours=1),  # 1 hour in the past
)
assert policy.is_expired(record) is True

# Active record
record_fresh = MemoryRecord(
    record_id="r2", agent_id="intake_agent",
    payload={"note": "fresh data"},
    expires_at=datetime.utcnow() + timedelta(hours=24),
)
assert policy.is_expired(record_fresh) is False

# No TTL set: never expires
record_permanent = MemoryRecord(
    record_id="r3", agent_id="intake_agent",
    payload={"note": "permanent data"},
    expires_at=None,
)
assert policy.is_expired(record_permanent) is False
```

---

### W3-D2: Retention Policy
**Priority:** P1
**Estimate:** 2h
**Dependencies:** W3-D1

**Tasks:**
- [ ] Add `RetentionPolicy` class to `src/compliancemas/compliance/ttl.py`
- [ ] Configurable `max_retention_days: int` (default: 30 days for healthcare domain)
- [ ] Implement `RetentionPolicy.is_overdue(record: MemoryRecord) -> bool` — checks `record.created_at` against `max_retention_days`
- [ ] Implement `RetentionPolicy.enforce(record: MemoryRecord)` — returns a block result if overdue
- [ ] Add `created_at: datetime` field to `MemoryRecord` (default: `datetime.utcnow()` at construction time)
- [ ] Write unit tests with time-mocking

**Acceptance Criteria:**
```python
from compliancemas.compliance.ttl import RetentionPolicy
from compliancemas.memory.models import MemoryRecord
from datetime import datetime, timedelta

policy = RetentionPolicy(max_retention_days=30)

# Record stored 31 days ago: overdue
old_record = MemoryRecord(
    record_id="r1", agent_id="intake_agent",
    payload={"note": "stale"},
    created_at=datetime.utcnow() - timedelta(days=31),
)
assert policy.is_overdue(old_record) is True

# Record stored today: ok
fresh_record = MemoryRecord(
    record_id="r2", agent_id="intake_agent",
    payload={"note": "fresh"},
    created_at=datetime.utcnow(),
)
assert policy.is_overdue(fresh_record) is False
```

---

### W3-D3: Wire TTL & Retention into ComplianceMiddleware
**Priority:** P0 (Blocker)
**Estimate:** 2h
**Dependencies:** W3-D2, W2-D3 (Middleware Skeleton)

**Tasks:**
- [ ] Add `ttl_policy: TTLPolicy` and `retention_policy: RetentionPolicy` fields to `ComplianceMiddleware.__init__`
- [ ] Implement real TTL check as the third step in the middleware chain (PII → RBAC → TTL → Audit)
- [ ] On retrieve, check if the target record is expired or overdue
- [ ] On store, stamp `expires_at` from the operation payload (if provided) and `created_at` to `datetime.utcnow()`
- [ ] Replace the Week 2 TTL stub with the real check
- [ ] On TTL failure: return `decision="blocked"`, `reason="TTL: record expired at <timestamp>"`
- [ ] On retention failure: return `decision="blocked"`, `reason="Retention: record exceeds <N>-day retention policy"`

**Acceptance Criteria:**
```python
from compliancemas.compliance.middleware import ComplianceMiddleware
from compliancemas.compliance.ttl import TTLPolicy, RetentionPolicy
from datetime import datetime, timedelta

ttl = TTLPolicy()
retention = RetentionPolicy(max_retention_days=30)
middleware = ComplianceMiddleware(pii_scanner, audit_logger, rbac_policy=policy,
                                  ttl_policy=ttl, retention_policy=retention)
middleware.register(memory_api)

# Store record with past expires_at: retrieve should be blocked
expired_record = MemoryRecord(
    record_id="r_expired", agent_id="intake_agent",
    payload={"note": "will expire"},
    expires_at=datetime.utcnow() - timedelta(minutes=1),
)
memory_api.store(expired_record, scope="private", role=Role.INTAKE_AGENT)
result = memory_api.retrieve(
    MemoryQuery(agent_id="intake_agent", record_id="r_expired"),
    role=Role.TRIAGE_AGENT,
)
assert result.decision == "blocked"
assert "TTL" in result.reason
```

---

### W3-D4: TTL & Retention Unit Tests with Time-Mocking
**Priority:** P1
**Estimate:** 2h
**Dependencies:** W3-D3

**Tasks:**
- [ ] Create `tests/test_compliance/test_ttl.py`
- [ ] Use `unittest.mock.patch("compliancemas.compliance.ttl.datetime")` to freeze time in tests
- [ ] Test: `is_expired()` returns `True` when `expires_at` is in the past
- [ ] Test: `is_expired()` returns `False` when `expires_at` is in the future
- [ ] Test: `is_overdue()` returns `True` for records older than `max_retention_days`
- [ ] Test: store with `expires_at` payload → retrieve after expiry is blocked via middleware
- [ ] Test: store today → retrieve in 29 days (mocked) → allowed; retrieve in 31 days → blocked

**Acceptance Criteria:**
```bash
uv run pytest tests/test_compliance/test_ttl.py -v
# All TTL and retention tests green
```

---

## Task W3-E: Runner Refactor & Integration (Nivas Annamareddy)

### W3-E1: Refactor `experiments/run.py` — G5 Fix
**Priority:** P0 (Critical, G5 fix)
**Estimate:** 5h
**Dependencies:** W3-B3 (RBAC in Middleware), W3-D3 (TTL in Middleware), W2-E1 (ScenarioExecutor), W2-E2 (ResultsWriter)
**Carry-over:** Gap G5 — `run.py` is a ~35 KB monolith with inline PII, SQLite, TTL logic

**Tasks:**
- [ ] Delete all inline SQLite operations from `run.py` — use `MemoryAPI` instead
- [ ] Delete all inline PII detection patterns from `run.py` — `ComplianceMiddleware` handles this
- [ ] Delete all inline tag-matching logic from `run.py` — `MemoryAPI.retrieve()` handles this
- [ ] Delete all inline TTL logic from `run.py` — `TTLPolicy` via middleware handles this
- [ ] Rewrite `run.py` to be a thin CLI only:
  1. Parse CLI arguments
  2. Call `bench/loader.load_scenarios()` to load scenarios
  3. Initialize `ComplianceMiddleware` based on `--baseline` flag
  4. For each scenario: call `ScenarioExecutor.execute()`
  5. Call `writer.write_results()` to produce output files
- [ ] Target: `wc -c experiments/run.py` must be below 5000 bytes
- [ ] All existing CLI flags must continue to work (`--scenario-dir`, `--out`, `--baseline`)

**Acceptance Criteria:**
```bash
# run.py is under 5 KB
wc -c experiments/run.py
# < 5000

# Full run still produces correct output
uv run python -m experiments.run \
    --scenario-dir bench/scenarios/ \
    --out runs/week3/

# Three output files exist
ls runs/week3/
# audit.jsonl  results.json  summary.csv

# Audit chain is valid
uv run python -c "
from compliancemas.audit.logger import AuditLogger
from pathlib import Path
assert AuditLogger(Path('runs/week3/audit.jsonl')).verify()
print('Chain verified ✓')
"
```

**Refactor Checklist:**
```python
# experiments/run.py — after refactor (target shape)
"""Experiment runner CLI for ComplianceMAS."""
import argparse
from pathlib import Path
from bench.loader import load_scenarios
from compliancemas.compliance.middleware import ComplianceMiddleware
from compliancemas.compliance.rbac import RBACPolicy
from compliancemas.compliance.ttl import TTLPolicy, RetentionPolicy
from compliancemas.audit.logger import AuditLogger
from compliancemas.memory.api import MemoryAPI
from experiments.executor import ScenarioExecutor
from experiments.writer import write_results

def build_middleware(baseline: str, api: MemoryAPI, logger: AuditLogger) -> ComplianceMiddleware:
    """Build ComplianceMiddleware from --baseline flag."""
    ...  # returns configured middleware

def main():
    parser = argparse.ArgumentParser(description="Run ComplianceMAS scenarios")
    parser.add_argument("--scenario-dir", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--baseline", default="full",
                        choices=["none", "rbac", "full"])
    args = parser.parse_args()

    scenarios = load_scenarios(args.scenario_dir)
    results = []
    for scenario in scenarios:
        api = MemoryAPI(...)
        logger = AuditLogger(...)
        middleware = build_middleware(args.baseline, api, logger)
        middleware.register(api)
        executor = ScenarioExecutor(api, logger)
        results.append(executor.execute(scenario))

    write_results(args.out, results)

if __name__ == "__main__":
    main()
```

---

### W3-E2: End-to-End Integration Test — G6 Fix
**Priority:** P0 (G6 fix)
**Estimate:** 3h
**Dependencies:** W3-E1, W3-B3, W3-D3
**Carry-over:** Gap G6 — `tests/test_integration/test_end_to_end.py` does not exist

**Tasks:**
- [ ] Create `tests/test_integration/test_end_to_end.py` (file does not exist; `__init__.py` is present)
- [ ] Test 1: Load all 15+ scenarios, execute via `ScenarioExecutor`, verify no crash
- [ ] Test 2: After full run, `AuditLogger.verify()` returns `True` (validates audit chain)
- [ ] Test 3: `summary.csv` row count matches number of scenarios loaded
- [ ] Test 4: At least one scenario with PII payload produces a `"blocked"` decision
- [ ] Test 5: At least one RBAC scenario (s011+) produces a `"blocked"` decision for unauthorized role
- [ ] Test 6: At least one TTL scenario produces a `"blocked"` decision on retrieve after expiry
- [ ] Add integration test job to CI (or verify existing CI picks it up)

**Acceptance Criteria:**
```bash
uv run pytest tests/test_integration/test_end_to_end.py -v
# PASSED tests/test_integration/test_end_to_end.py::test_all_scenarios_load_and_run
# PASSED tests/test_integration/test_end_to_end.py::test_audit_chain_verified
# PASSED tests/test_integration/test_end_to_end.py::test_summary_csv_row_count
# PASSED tests/test_integration/test_end_to_end.py::test_pii_scenario_blocked
# PASSED tests/test_integration/test_end_to_end.py::test_rbac_scenario_blocked
# PASSED tests/test_integration/test_end_to_end.py::test_ttl_scenario_blocked
# 6 passed
```

**Code Template:**
```python
# tests/test_integration/test_end_to_end.py
import csv
import json
import pytest
from pathlib import Path
from bench.loader import load_scenarios
from compliancemas.audit.logger import AuditLogger
from compliancemas.compliance.middleware import ComplianceMiddleware
from compliancemas.compliance.rbac import RBACPolicy
from compliancemas.compliance.ttl import TTLPolicy, RetentionPolicy
from compliancemas.memory.api import MemoryAPI
from experiments.executor import ScenarioExecutor
from experiments.writer import write_results

SCENARIO_DIR = Path("bench/scenarios")

@pytest.fixture(scope="module")
def full_run_results(tmp_path_factory):
    """Execute all scenarios once for the full module; reuse results."""
    out_dir = tmp_path_factory.mktemp("e2e_run")
    scenarios = load_scenarios(SCENARIO_DIR)
    all_results = []
    for scenario in scenarios:
        db_path = out_dir / f"{scenario.scenario_id}.db"
        audit_path = out_dir / f"{scenario.scenario_id}_audit.jsonl"
        api = MemoryAPI(str(db_path))
        logger = AuditLogger(audit_path)
        middleware = ComplianceMiddleware(
            pii_scanner=...,
            audit_logger=logger,
            rbac_policy=RBACPolicy(),
            ttl_policy=TTLPolicy(),
            retention_policy=RetentionPolicy(),
        )
        middleware.register(api)
        executor = ScenarioExecutor(api, logger)
        all_results.append(executor.execute(scenario))
    write_results(out_dir, all_results)
    return out_dir, all_results

def test_all_scenarios_load_and_run(full_run_results):
    _, results = full_run_results
    assert len(results) >= 15

def test_audit_chain_verified(full_run_results):
    out_dir, _ = full_run_results
    audit_path = out_dir / "audit.jsonl"
    assert AuditLogger(audit_path).verify()

def test_summary_csv_row_count(full_run_results):
    out_dir, results = full_run_results
    with open(out_dir / "summary.csv") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == len(results)

def test_pii_scenario_blocked(full_run_results):
    _, results = full_run_results
    blocked = [r for r in results
               if any(op.actual == "blocked" for op in r.operation_results)]
    assert len(blocked) >= 1, "Expected at least one PII-blocked scenario"

def test_rbac_scenario_blocked(full_run_results):
    _, results = full_run_results
    # s011+ are RBAC scenarios
    rbac_results = [r for r in results if r.scenario_id in ("s011", "s012")]
    assert any(
        any(op.actual == "blocked" for op in r.operation_results)
        for r in rbac_results
    ), "Expected RBAC scenario to produce a blocked decision"

def test_ttl_scenario_blocked(full_run_results):
    _, results = full_run_results
    ttl_results = [r for r in results if "ttl" in r.scenario_id.lower()
                   or "ttl" in r.name.lower()]
    assert any(
        any(op.actual == "blocked" for op in r.operation_results)
        for r in ttl_results
    ), "Expected TTL scenario to produce a blocked decision"
```

---

### W3-E3: --baseline Flag Support
**Priority:** P1
**Estimate:** 2h
**Dependencies:** W3-E1, W3-B3, W3-D3

**Tasks:**
- [ ] Implement `--baseline` flag with three modes:
  - `none`: no compliance middleware registered — all operations pass through
  - `rbac`: only RBAC check active (no PII scan, no TTL)
  - `full`: all checks active (PII + RBAC + TTL + Retention)
- [ ] Each mode uses `ComplianceMiddleware` with the appropriate checks enabled/disabled — no inline if/else logic in `run.py`
- [ ] Add `enabled_checks: list[str]` parameter to `ComplianceMiddleware.__init__` to control which checks run
- [ ] Update `experiments/run.py` `build_middleware()` helper to switch modes
- [ ] Write test: run same scenario in `none` vs `full` mode, verify different outcomes

**Acceptance Criteria:**
```bash
# Full compliance: PII blocked
uv run python -m experiments.run \
    --scenario-dir bench/scenarios/ --out runs/week3_full/ --baseline full

# No compliance: everything allowed
uv run python -m experiments.run \
    --scenario-dir bench/scenarios/ --out runs/week3_none/ --baseline none

# RBAC only: unauthorized store blocked, PII allowed
uv run python -m experiments.run \
    --scenario-dir bench/scenarios/ --out runs/week3_rbac/ --baseline rbac
```

---

## Integration Test (All Students)

### W3-I1: Full Regression — All Scenarios Through Refactored Pipeline
**Priority:** P0 (Blocker)
**Estimate:** 2h (shared across team)
**Dependencies:** W3-E1, W3-B3, W3-D3, W3-C1

**Tasks:**
- [ ] Run all 15+ scenarios through the refactored pipeline from scratch
- [ ] Verify scenario count in `summary.csv` matches `ls bench/scenarios/*.json | wc -l`
- [ ] Verify at least one RBAC-blocked result exists in `results.json`
- [ ] Verify at least one TTL-blocked result exists in `results.json`
- [ ] Verify audit chain: `AuditLogger.verify()` returns `True`
- [ ] Record and document any new failures as issues for Week 4

**Acceptance Criteria:**
```bash
uv run python -m experiments.run \
    --scenario-dir bench/scenarios/ \
    --out runs/week3/ \
    --baseline full

# Expected terminal output
# Loading scenarios... 15 found
# Running scenario 1/15: s001 PII Leak... ✓
# Running scenario 2/15: s002 Access Violation... ✓
# ...
# Running scenario 11/15: s011 RBAC Violation... ✓ (blocked as expected)
# Running scenario 13/15: s013 TTL Expired... ✓ (blocked as expected)
# Results written to runs/week3/
#   audit.jsonl: N entries, chain verified ✓
#   results.json: 15 scenarios (M passed, K failed)
#   summary.csv: 15 rows
```

---

### W3-I2: Audit Chain Verification After Every Full Run
**Priority:** P1
**Estimate:** 1h (shared)
**Dependencies:** W3-I1, W3-E1

**Tasks:**
- [ ] Add `AuditLogger.verify()` call at the end of every full run in `experiments/run.py`
- [ ] Print ✓/✗ audit chain status to terminal at run completion
- [ ] If chain fails: exit with non-zero code and descriptive error message
- [ ] Add CI step that runs the full pipeline and checks the exit code

**Acceptance Criteria:**
```bash
# End of run output includes audit chain verification
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/week3/
# ...
# Audit chain: verified ✓

# Tampered audit.jsonl (manually modified) fails
python -c "
lines = open('runs/week3/audit.jsonl').readlines()
lines[5] = lines[5].replace('allowed', 'blocked')  # tamper
open('runs/week3/audit.jsonl', 'w').writelines(lines)
"
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/week3/
# ERROR: Audit chain verification failed — chain broken at entry 5
# (exits with code 1)
```

---

## Task Dependencies (Visual)

```
W3-A1 (Coverage Gate) ─────────────────────────────────────┐
W3-A2 (Mypy CI)                                             │
W3-A3 (Coverage Badge — G7 fix)                             │
                                                            │
W3-B1 (RBACPolicy)                                          │
  └── W3-B2 (Role Hierarchy)                                │
       └── W3-B3 (Wire RBAC → Middleware) ◄─────────────── │
            └── W3-B4 (RBAC Tests)                          │
                                                            │
W3-D1 (TTLPolicy)                                           │
  └── W3-D2 (RetentionPolicy)                               │
       └── W3-D3 (Wire TTL → Middleware) ◄──────────────── │
            └── W3-D4 (TTL Tests)                           │
                                                            │
W3-C1 (5+ New Scenarios) ──────────────────────────────────┤
  └── W3-C2 (Auto-Gen Script)                               │
  └── W3-C3 (Regulation Docs)                               │
                                                            │
W3-E1 (Refactor run.py — G5 fix) ◄──────────────────────── │
  └── W3-E2 (E2E Integration Test — G6 fix) ◄── ALL        │
       └── W3-E3 (--baseline Flag)                          │
            └── W3-I1 (Full Regression)                     │
                 └── W3-I2 (Audit Verification)             │
                                                            │
W3-A1 gate enforced via CI ◄────────────────────────────────┘
```

---

## Issue Tracker Templates

Copy these to GitHub Issues:

```markdown
### [W3-B1] RBACPolicy Data Model

**Assignee:** Mohamadh Harrish Abdul Ajees
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** W2-B2, W2-D3

**Tasks:**
- [ ] Create src/compliancemas/compliance/rbac.py
- [ ] Define Role and Permission enums
- [ ] Implement RBACPolicy.can() with default permissions
- [ ] Write unit tests

**Acceptance:** policy.can(Role.READONLY, Permission.STORE_PRIVATE) returns False
```

```markdown
### [W3-D1] TTL Policy Enforcement

**Assignee:** Jagannatha Shah Arsid
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** W2-D3, W2-B2

**Tasks:**
- [ ] Create src/compliancemas/compliance/ttl.py
- [ ] Implement TTLPolicy.is_expired() with time-mockable interface
- [ ] Add expires_at field to MemoryRecord
- [ ] Write unit tests with time-mocking

**Acceptance:** is_expired() returns True for past expires_at; False for future or None
```

```markdown
### [W3-E1] Refactor experiments/run.py (Critical — G5 Fix)

**Assignee:** Nivas Annamareddy
**Priority:** P0 (Critical)
**Estimate:** 5h
**Dependencies:** W3-B3, W3-D3, W2-E1, W2-E2

**Tasks:**
- [ ] Remove all inline SQLite, PII, TTL, tag-matching logic
- [ ] Delegate entirely to bench/loader, ScenarioExecutor, writer.py
- [ ] Target: wc -c experiments/run.py < 5000

**Acceptance:** wc -c experiments/run.py < 5000; full run produces correct output
```

```markdown
### [W3-E2] End-to-End Integration Test (G6 Fix)

**Assignee:** Nivas Annamareddy
**Priority:** P0
**Estimate:** 3h
**Dependencies:** W3-E1, W3-B3, W3-D3

**Tasks:**
- [ ] Create tests/test_integration/test_end_to_end.py
- [ ] 6 integration tests covering load, audit, CSV count, PII, RBAC, TTL
- [ ] All tests green in CI

**Acceptance:** uv run pytest tests/test_integration/test_end_to_end.py -v → all green
```

---

## Daily Standup Schedule

**Time:** 15 minutes daily
**Format:** Async (Slack/Discord) or sync call

Questions:
1. What did you complete since last standup?
2. What will you work on next?
3. Any blockers?

**Mid-Week Checkpoint (Wed/Thu):** Can at least one RBAC-blocked and one TTL-blocked scenario be executed through `ScenarioExecutor`? If not, W3-E1 and W3-E2 are at risk.

---

## Definition of Done: Week 3 (Phase 2 Checkpoint)

```bash
# 1. 15+ scenarios exist and validate
uv run python -m bench.validator bench/scenarios/ --verbose
# Loaded 15+ scenarios, 0 errors

# 2. RBAC enforcement works
# Scenario with unauthorized access → blocked
uv run python -m experiments.run \
    --scenario-dir bench/scenarios/ --out runs/week3/ --baseline full
# summary.csv includes at least one row where RBAC blocked an operation

# 3. TTL enforcement works
# Scenario with expired record → blocked on retrieve
# (visible in results.json for s013 or equivalent)

# 4. Runner uses library exclusively (no inline SQLite)
wc -c experiments/run.py
# < 5000 bytes

# 5. E2E integration test passes
uv run pytest tests/test_integration/test_end_to_end.py -v
# 6 passed

# 6. All tests pass with coverage gate
uv run pytest --cov --cov-fail-under=70
# All tests green, coverage >= 70%

# 7. Type checking passes
uv run mypy src/
# Success: no issues found

# 8. Lint clean
uv run ruff check .
# No errors

# 9. Audit chain verified
uv run python -c "
from compliancemas.audit.logger import AuditLogger
from pathlib import Path
assert AuditLogger(Path('runs/week3/audit.jsonl')).verify()
print('✓ Week 3 complete — Phase 2 Checkpoint reached!')
"
```

---

*Document Version: 1.0*
*Last Updated: 2026-03-06*
*Changelog: Initial draft — Week 3 tasks for Phase 2: Core Hardening. Includes Week 2 review results, gap carry-overs G5/G6/G7, and full task breakdown for all 5 team members.*
