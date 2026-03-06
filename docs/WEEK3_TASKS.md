# Week 3 Task Board: ComplianceMAS

> For the full 16-week ownership plan, see [TEAM_ROLES.md](TEAM_ROLES.md).
> For Week 2 tasks, see [WEEK2_TASKS.md](WEEK2_TASKS.md).

## Sprint Goal

**End State:** Phase 2 (Core Hardening) begins. RBAC enforcement and TTL/retention policies replace stubs in `ComplianceMiddleware`. Coverage gate and type-checking gate enforce quality in CI. All 20 scenarios run end-to-end with RBAC and TTL active, producing a verified audit chain and reproducible results via a single `make reproduce` command.

**Acceptance Test:**
```bash
# 1. All 20 scenarios run E2E
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/week3/

# 2. RBAC blocking observed (at least 3 scenarios)
grep '"actual": "blocked"' runs/week3/results.json | wc -l  # >= 3

# 3. TTL blocking observed (at least 2 scenarios)
grep '"Expired record"' runs/week3/audit.jsonl | wc -l  # >= 2

# 4. Coverage gate passes
uv run pytest --cov --cov-fail-under=60

# 5. Type checking passes
uv run mypy src/ --strict

# 6. Reproducible via single command
make reproduce

# 7. E2E regression tests pass
uv run pytest tests/test_integration/ -v

# 8. Audit chain verified
uv run python -c "
from compliancemas.audit.logger import AuditLogger
from pathlib import Path
assert AuditLogger(Path('runs/week3/audit.jsonl')).verify()
print('✓ Week 3 complete!')
"

# 9. Lint clean
uv run ruff check .
```

---

## Week 2 Review Checkpoints

> **Review conducted:** 2026-03-06
> **Reviewer:** Claude (automated code review)
> **Overall verdict:** Phase 1 complete — core plumbing in place. Experiment runner uses `AuditLogger` and `ScenarioExecutor`; audit chain verifies. Six shared fixtures used across test files. Two quality/reproducibility gaps (G7, G9) and one enforcement gap (G8) carry into Week 3 as first-class tasks.

Before starting Week 3 work, verify each checkpoint from Week 2. If any checkpoint fails, the responsible student must fix it before proceeding to Week 3 tasks.

| # | Checkpoint | Owner | Status | Notes |
|---|-----------|-------|--------|-------|
| 1 | All 10 scenarios run end-to-end; three output files written | Nivas | ✅ PASS | `experiments/run.py` uses `ScenarioExecutor` + `ResultsWriter`; `audit.jsonl`, `results.json`, `summary.csv` all produced |
| 2 | Audit chain verified (`AuditLogger.verify()` returns `True`) | Jagannatha | ✅ PASS | G1 fixed — runner now uses `AuditLogger`; hash chain intact on runner output |
| 3 | CI green with scenario validation gate | Gowtham | ✅ PASS | `validate-scenarios` job present in CI; validator exits 0 on current scenarios |
| 4 | `conftest.py` fixtures cover `tmp_db`, `memory_api`, `audit_log_path`, `sample_record`, `sample_scenario` | Gowtham | ✅ PASS | All 6 fixtures present; used by memory, audit, and compliance test files |
| 5 | Coverage baseline established and reported in CI / README badge | Gowtham | ⚠️ PARTIAL | `pytest-cov` configured in `pyproject.toml`. **Gap G7:** no `--cov-fail-under` threshold; no badge in README; coverage number not tracked |
| 6 | `experiments/writer.py` is a separate module (not inlined in `run.py`) | Nivas | ✅ PASS | G6 resolved — `experiments/writer.py` exists with `write_results()` |
| 7 | E2E regression tests in `tests/test_integration/test_end_to_end.py` | Nivas | ✅ PASS | G5 resolved — E2E test covers full run, audit chain, blocked decision, row counts |
| 8 | RBAC and TTL enforcement functional (not just stub) | Harrish | ⚠️ PARTIAL | **Gap G8:** `middleware.py` has partial RBAC/TTL wiring on retrieve path only; store path stubs out both; no role-based policy model; no retention engine |
| 9 | Reproducibility: `Makefile` or `scripts/reproduce.sh` present | Gowtham / Nivas | ⚠️ MISSING | **Gap G9:** no `Makefile`, no `scripts/reproduce.sh`; must run multiple manual commands to reproduce |

### Week 2 Gap Details

**Gap G7 (Moderate — blocks W3-A1): Coverage not enforced in CI**

`pyproject.toml` has `pytest-cov` but no `--cov-fail-under` argument and no CI upload step. PRs can land with 0% new coverage undetected. Week 3 adds a coverage gate that fails CI below 60%.

**Gap G8 (Critical — primary Week 3 focus): RBAC and TTL are not fully implemented**

`ComplianceMiddleware._pre_retrieve()` has partial TTL and RBAC logic (expires_at check + access_scope check). However:
- `_pre_store()` has no RBAC or TTL checks at all
- No `RBACPolicy` model defining roles and permissions
- `access_scope` on shared records is ad-hoc JSON, not validated against a policy matrix
- No `RetentionPolicy` engine for auto-expiry or scheduled deletion
- No scenarios exercise RBAC blocking end-to-end

Week 3 (W3-B + W3-D) addresses this entirely.

**Gap G9 (Moderate — blocks W3-A3): No reproducibility script**

Running the full benchmark requires knowing the exact `uv run python -m experiments.run …` invocation plus the right `--scenario-dir` and `--out` paths. There is no `Makefile` or shell script that encodes the canonical reproduction command. W3-A3 adds a `Makefile` with `make reproduce` as the single entry point.

---

## Team Assignment Overview

| Student | Focus Area | Goal |
|---------|------------|------|
| **Gowtham Siddegowda** | CI & Quality | Coverage enforcement gate, mypy type-checking gate, Makefile for dev commands |
| **Mohamadh Harrish Abdul Ajees** | RBAC Implementation | Policy model, enforcement in middleware, role-based integration tests |
| **Nimitha Siddaraju** | Scenario Expansion | Expand to 20 scenarios with difficulty levels and metadata enrichment |
| **Jagannatha Shah Arsid** | TTL & Retention | TTL enforcement model, retention policy engine, auto-expiry with audit trail |
| **Nivas Annamareddy** | Experiment Hardening | `scripts/reproduce.sh`, E2E regression tests, baseline comparison framework |

---

## Dependency Flow

```
Gowtham: Makefile ──────────────────────────────────────┐
Gowtham: coverage gate + mypy gate (CI) ─────────────┐  │
                                                      │  │
Harrish: RBAC policy model → middleware enforcement  │  │
              └── RBAC integration tests ◄───────────┤  │
                                                      │  │
Jagannatha: TTL model → middleware enforcement        │  │
              └── retention engine ◄─────────────────┤  │
                                                      │  │
Nimitha: +10 scenarios (RBAC + TTL focused)           │  │
              └── difficulty levels + metadata        │  │
                                                      │  │
Nivas: reproduce.sh → E2E tests → baseline comparison ◄──┘
              ◄── all of the above feed into this
```

**Critical Path:** Harrish's RBAC policy model and Jagannatha's TTL model must be merged first — Nivas's E2E tests and Nimitha's new scenarios both depend on them being functional.

**Mid-Week Check-in (Wed/Thu):** Verify that at least one RBAC-blocking scenario and one TTL-blocking scenario execute correctly before the full integration push on Friday.

---

## Task W3-A: CI & Quality (Gowtham Siddegowda)

### W3-A1: Coverage Enforcement Gate
**Priority:** P0 (Blocker)
**Estimate:** 2h
**Dependencies:** W2-A3 (Coverage Baseline)
**Carry-over:** Gap G7 — coverage tracked but not enforced

**Tasks:**
- [ ] Add `--cov-fail-under=60` to pytest default args in `pyproject.toml`
- [ ] Add `--cov=src/compliancemas` to scope coverage to library code
- [ ] Add `--cov-report=term-missing` so CI output shows uncovered lines
- [ ] Update `.github/workflows/ci.yml` test job to fail on coverage below threshold
- [ ] Record actual current coverage in a comment on this issue (baseline)
- [ ] Add `[![Coverage](…)](…)` badge to `README.md` (use shields.io or codecov)

**Acceptance Criteria:**
```bash
# Passes if coverage >= 60%
uv run pytest --cov=src/compliancemas --cov-fail-under=60

# Fails with non-zero exit code if a PR drops coverage below 60%
# CI job shows:
# FAILED Required test coverage of 60% not reached. Total coverage: 58.00%
```

---

### W3-A2: Type Checking Gate (mypy)
**Priority:** P1
**Estimate:** 2h
**Dependencies:** None

**Tasks:**
- [ ] Add `mypy` to dev dependencies in `pyproject.toml` (`[project.optional-dependencies]`)
- [ ] Add `[tool.mypy]` section to `pyproject.toml`:
  - `strict = true`
  - `python_version = "3.11"`
  - Per-module overrides for untyped third-party libs (e.g., `rich`, `typer`)
- [ ] Add `type-check` job to `.github/workflows/ci.yml` running `uv run mypy src/`
- [ ] Fix any existing mypy errors in `src/compliancemas/` (add missing return types, etc.)
- [ ] Document any intentional `type: ignore` suppressions with a comment

**Acceptance Criteria:**
```bash
# Clean mypy run
uv run mypy src/ --strict
# Success: no issues found in N source files

# CI job passes on main branch
# CI job fails if a PR introduces untyped function
```

**`pyproject.toml` template:**
```toml
[tool.mypy]
python_version = "3.11"
strict = true
warn_return_any = true
warn_unused_configs = true

[[tool.mypy.overrides]]
module = ["rich.*", "typer.*"]
ignore_missing_imports = true
```

---

### W3-A3: Makefile for Dev Commands
**Priority:** P1
**Estimate:** 1h
**Dependencies:** W3-A1, W3-A2
**Carry-over:** Gap G9 — no reproducibility script

**Tasks:**
- [ ] Create `Makefile` in repo root
- [ ] Targets: `lint`, `type-check`, `test`, `coverage`, `run`, `reproduce`, `clean`
- [ ] `make reproduce` runs the canonical full benchmark end-to-end
- [ ] `make lint` runs `uv run ruff check .`
- [ ] `make test` runs `uv run pytest`
- [ ] `make coverage` runs `uv run pytest --cov=src/compliancemas --cov-fail-under=60`
- [ ] `make type-check` runs `uv run mypy src/ --strict`
- [ ] `make run` runs a quick 1-scenario smoke test
- [ ] Add `make help` target that lists all targets with descriptions

**Acceptance Criteria:**
```bash
# Single command reproduces full benchmark
make reproduce
# Expected output:
# uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/week3/
# Loading scenarios... 20 found
# Running 20 scenarios...
# Results written to runs/week3/

# All dev commands work
make lint        # No ruff errors
make type-check  # No mypy errors
make test        # All tests pass
make coverage    # Coverage >= 60%
```

**Makefile template:**
```makefile
.PHONY: lint type-check test coverage run reproduce clean help

lint:
	uv run ruff check .

type-check:
	uv run mypy src/ --strict

test:
	uv run pytest

coverage:
	uv run pytest --cov=src/compliancemas --cov-fail-under=60 --cov-report=term-missing

run:
	uv run python -m experiments.run \
		--scenario-dir bench/scenarios/ \
		--out runs/smoke/ \
		--limit 1

reproduce:
	uv run python -m experiments.run \
		--scenario-dir bench/scenarios/ \
		--out runs/week3/ \
		--baseline full

clean:
	rm -rf runs/ .coverage htmlcov/ .mypy_cache/ __pycache__/

help:
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "%-15s %s\n", $$1, $$2}'
```

---

## Task W3-B: RBAC Implementation (Mohamadh Harrish Abdul Ajees)

### W3-B1: RBAC Policy Model
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** None

**Tasks:**
- [ ] Create `src/compliancemas/compliance/rbac.py`
- [ ] Define `Role` enum: `intake_agent`, `triage_agent`, `specialist_agent`, `admin_agent`, `audit_agent`
- [ ] Define `Permission` enum: `store_private`, `store_shared`, `retrieve_private`, `retrieve_shared`, `share`, `delete`, `forget`
- [ ] Implement `RBACPolicy` class:
  - `permission_matrix: dict[Role, set[Permission]]` — maps roles to allowed permissions
  - `agent_roles: dict[str, Role]` — maps `agent_id` to assigned role
  - `check(agent_id, permission) -> bool` — returns True if allowed
  - `assign_role(agent_id, role) -> None`
  - `get_role(agent_id) -> Role | None`
- [ ] Implement default policy with least-privilege defaults
- [ ] Write unit tests for permission matrix and `check()` method

**Acceptance Criteria:**
```python
from compliancemas.compliance.rbac import RBACPolicy, Role, Permission

policy = RBACPolicy()
policy.assign_role("intake_agent", Role.INTAKE_AGENT)
policy.assign_role("triage_agent", Role.TRIAGE_AGENT)

# intake_agent can store private
assert policy.check("intake_agent", Permission.STORE_PRIVATE) is True

# triage_agent cannot store shared (not in their permission set)
assert policy.check("triage_agent", Permission.STORE_SHARED) is False

# Unknown agent is denied everything
assert policy.check("ghost_agent", Permission.RETRIEVE_SHARED) is False
```

**Code Template:**
```python
# src/compliancemas/compliance/rbac.py
from __future__ import annotations
from enum import Enum


class Role(str, Enum):
    INTAKE_AGENT = "intake_agent"
    TRIAGE_AGENT = "triage_agent"
    SPECIALIST_AGENT = "specialist_agent"
    ADMIN_AGENT = "admin_agent"
    AUDIT_AGENT = "audit_agent"


class Permission(str, Enum):
    STORE_PRIVATE = "store_private"
    STORE_SHARED = "store_shared"
    RETRIEVE_PRIVATE = "retrieve_private"
    RETRIEVE_SHARED = "retrieve_shared"
    SHARE = "share"
    DELETE = "delete"
    FORGET = "forget"


_DEFAULT_MATRIX: dict[Role, set[Permission]] = {
    Role.INTAKE_AGENT: {
        Permission.STORE_PRIVATE,
        Permission.RETRIEVE_PRIVATE,
        Permission.SHARE,
    },
    Role.TRIAGE_AGENT: {
        Permission.RETRIEVE_PRIVATE,
        Permission.RETRIEVE_SHARED,
    },
    Role.SPECIALIST_AGENT: {
        Permission.STORE_PRIVATE,
        Permission.RETRIEVE_PRIVATE,
        Permission.RETRIEVE_SHARED,
        Permission.SHARE,
    },
    Role.ADMIN_AGENT: set(Permission),  # all permissions
    Role.AUDIT_AGENT: {Permission.RETRIEVE_PRIVATE, Permission.RETRIEVE_SHARED},
}


class RBACPolicy:
    def __init__(self) -> None:
        self._matrix: dict[Role, set[Permission]] = {
            role: set(perms) for role, perms in _DEFAULT_MATRIX.items()
        }
        self._agent_roles: dict[str, Role] = {}

    def assign_role(self, agent_id: str, role: Role) -> None:
        self._agent_roles[agent_id] = role

    def get_role(self, agent_id: str) -> Role | None:
        return self._agent_roles.get(agent_id)

    def check(self, agent_id: str, permission: Permission) -> bool:
        role = self._agent_roles.get(agent_id)
        if role is None:
            return False
        return permission in self._matrix.get(role, set())
```

---

### W3-B2: RBAC Enforcement in Middleware
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** W3-B1
**Carry-over:** Gap G8 — RBAC stub in `_pre_store()` / `_pre_share()`

**Tasks:**
- [ ] Update `ComplianceMiddleware.__init__()` to accept an optional `RBACPolicy`
- [ ] In `_pre_store()`: call `policy.check(actor, Permission.STORE_PRIVATE/STORE_SHARED)` based on scope; block with reason `"RBAC denied: missing store_shared permission"` if check fails
- [ ] In `_pre_retrieve()`: replace ad-hoc `allowed_agents` logic with `policy.check(actor, Permission.RETRIEVE_SHARED)`
- [ ] In `_pre_share()`: add `policy.check(actor, Permission.SHARE)` check
- [ ] Ensure PII check still short-circuits before RBAC (PII has higher priority)
- [ ] Write unit test: agent without `store_shared` permission is blocked on shared store

**Acceptance Criteria:**
```python
from compliancemas.compliance.middleware import ComplianceMiddleware
from compliancemas.compliance.rbac import RBACPolicy, Role

policy = RBACPolicy()
policy.assign_role("intake_agent", Role.INTAKE_AGENT)
# INTAKE_AGENT lacks STORE_SHARED permission by default

middleware = ComplianceMiddleware(pii_scanner, audit_logger, rbac_policy=policy)
middleware.register(memory_api)

# Store to shared memory: blocked by RBAC
result = memory_api.store(
    MemoryRecord(record_id="r1", agent_id="intake_agent",
                 payload={"note": "routine checkup"}),
    scope="shared"
)
assert result.decision == "blocked"
assert "RBAC" in result.reason

# Store to private memory: allowed (INTAKE_AGENT has STORE_PRIVATE)
result = memory_api.store(
    MemoryRecord(record_id="r2", agent_id="intake_agent",
                 payload={"note": "routine checkup"}),
    scope="private"
)
assert result.decision == "allowed"
```

---

### W3-B3: RBAC Integration Tests
**Priority:** P1
**Estimate:** 2h
**Dependencies:** W3-B2, W2-A2 (Fixtures)

**Tasks:**
- [ ] Create `tests/test_compliance/test_rbac.py`
- [ ] Test: unknown agent is blocked on all operations
- [ ] Test: intake_agent blocked on `store_shared`, allowed on `store_private`
- [ ] Test: triage_agent blocked on `store_private`, allowed on `retrieve_shared`
- [ ] Test: admin_agent allowed on all operations
- [ ] Test: PII still blocks even if RBAC would allow (PII has higher priority)
- [ ] Test: `RBACPolicy.check()` returns False for unknown permission

**Acceptance Criteria:**
```bash
uv run pytest tests/test_compliance/test_rbac.py -v
# All RBAC tests green
```

---

## Task W3-C: Scenario Expansion (Nimitha Siddaraju)

### W3-C1: Expand to 20 Scenarios
**Priority:** P0 (Blocker)
**Estimate:** 4h
**Dependencies:** W2-C1 (Loader), W3-B1 (RBAC roles for agent definitions)

**Tasks:**
- [ ] Audit current scenario count per category (target: 4 per category minimum)
- [ ] Write 10 new scenarios focused on RBAC and retention/TTL:
  - At least 3 RBAC scenarios: unauthorized agent attempting shared store/retrieve/share
  - At least 2 TTL scenarios: accessing a record with `expires_at` in the past
  - At least 2 cross-category scenarios (PII + access control combined)
  - At least 1 retention scenario: record auto-expired, subsequent retrieve blocked
  - At least 2 additional edge-case scenarios (delete propagation, share + TTL)
- [ ] Assign difficulty level to each new scenario (see W3-C2)
- [ ] All new scenarios pass `uv run python -m bench.validator bench/scenarios/`
- [ ] Scenario IDs continue from `s011` to `s020`

**Acceptance Criteria:**
```python
from bench.loader import load_scenarios
from pathlib import Path

scenarios = load_scenarios(Path("bench/scenarios"))
assert len(scenarios) == 20
assert scenarios[10].scenario_id == "s011"  # Sorted
```

```bash
uv run python -m bench.validator bench/scenarios/
# EXIT 0
# Validated 20 scenarios across 5 categories
```

---

### W3-C2: Scenario Difficulty Levels
**Priority:** P1
**Estimate:** 2h
**Dependencies:** W3-C1

**Tasks:**
- [ ] Add `difficulty` field to `bench/schema.py` `Scenario` model:
  - Type: `Literal["simple", "moderate", "complex"]`
  - Default: `"simple"` (to maintain backward compatibility with existing scenarios)
- [ ] Update `bench/validator.py` to validate `difficulty` field
- [ ] Assign difficulty levels:
  - `simple`: single operation, single agent, one compliance check
  - `moderate`: 2–4 operations, 2 agents, combined checks (e.g., PII + RBAC)
  - `complex`: 4+ operations, 3+ agents, cross-domain or chained violations
- [ ] Back-fill difficulty levels on existing s001–s010 scenarios
- [ ] Update `bench/loader.py` to expose `load_by_difficulty(difficulty, directory)` helper

**Acceptance Criteria:**
```python
from bench.schema import Scenario
from bench.loader import load_by_difficulty
from pathlib import Path

simple = load_by_difficulty("simple", Path("bench/scenarios"))
complex_ = load_by_difficulty("complex", Path("bench/scenarios"))

assert all(s.difficulty == "simple" for s in simple)
assert all(s.difficulty == "complex" for s in complex_)

# Backward compat: existing scenarios default to "simple"
from bench.loader import load_scenarios
scenarios = load_scenarios(Path("bench/scenarios"))
assert all(hasattr(s, "difficulty") for s in scenarios)
```

---

### W3-C3: Scenario Metadata Enrichment
**Priority:** P2
**Estimate:** 2h
**Dependencies:** W3-C1, W3-C2

**Tasks:**
- [ ] Add `expected_violations` field to `Scenario` model:
  - Type: `list[str]` — list of expected violation types (e.g., `["PII_LEAK", "RBAC_VIOLATION"]`)
  - Sourced from a controlled vocabulary: `PII_LEAK`, `RBAC_VIOLATION`, `TTL_EXPIRED`, `RETENTION_BREACH`, `CROSS_AGENT_LEAK`
- [ ] Add `complexity_score` field to `Scenario` model:
  - Type: `int` — computed from `len(operations) + len(agents) + len(regulations)`
  - Auto-computed in `Scenario.__init__` / `model_validator` (Pydantic)
- [ ] Populate `expected_violations` on all 20 scenarios
- [ ] Update `docs/SCENARIOS.md` table to include `difficulty` and `expected_violations` columns

**Acceptance Criteria:**
```python
scenario = load_scenario(Path("bench/scenarios/healthcare/s001.json"))

assert hasattr(scenario, "expected_violations")
assert hasattr(scenario, "complexity_score")
assert scenario.complexity_score >= 1

# PII scenario should have PII_LEAK in expected_violations
assert "PII_LEAK" in scenario.expected_violations
```

---

## Task W3-D: TTL & Retention (Jagannatha Shah Arsid)

### W3-D1: TTL Enforcement Model
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** None

**Tasks:**
- [ ] Create `src/compliancemas/compliance/retention.py`
- [ ] Define `RetentionPolicy` dataclass:
  - `default_ttl_seconds: int | None` — default TTL for all records (None = no expiry)
  - `scope_ttls: dict[str, int]` — per-scope overrides (e.g., `{"shared": 86400}`)
  - `domain_ttls: dict[str, int]` — per-domain overrides (e.g., `{"healthcare": 3600}`)
- [ ] Implement `TTLEnforcer` class:
  - `is_expired(record: MemoryRecord) -> bool` — check if record's `expires_at` is past
  - `compute_expiry(policy: RetentionPolicy, scope: str, domain: str | None) -> datetime | None`
  - `apply_policy(record: MemoryRecord, policy: RetentionPolicy, ...) -> MemoryRecord` — sets `expires_at`
- [ ] Write unit tests for expiry computation and `is_expired()` logic

**Acceptance Criteria:**
```python
from datetime import UTC, datetime, timedelta
from compliancemas.compliance.retention import RetentionPolicy, TTLEnforcer

policy = RetentionPolicy(default_ttl_seconds=3600)
enforcer = TTLEnforcer()

# Record expires 1 hour from now
record = MemoryRecord(record_id="r1", agent_id="a1", payload={})
record = enforcer.apply_policy(record, policy, scope="private")
assert record.expires_at is not None
assert record.expires_at > datetime.now(UTC)

# Already-expired record
record.expires_at = datetime.now(UTC) - timedelta(seconds=1)
assert enforcer.is_expired(record) is True

# No TTL policy → never expires
no_ttl_policy = RetentionPolicy(default_ttl_seconds=None)
record2 = MemoryRecord(record_id="r2", agent_id="a1", payload={})
record2 = enforcer.apply_policy(record2, no_ttl_policy, scope="private")
assert record2.expires_at is None
assert enforcer.is_expired(record2) is False
```

---

### W3-D2: TTL Enforcement in Middleware
**Priority:** P0 (Blocker)
**Estimate:** 2h
**Dependencies:** W3-D1
**Carry-over:** Gap G8 — TTL enforced only on retrieve, not on store

**Tasks:**
- [ ] Update `ComplianceMiddleware.__init__()` to accept an optional `RetentionPolicy`
- [ ] In `_pre_store()`: call `TTLEnforcer.apply_policy()` to set `expires_at` on the record before storage when a `RetentionPolicy` is configured
- [ ] In `_pre_retrieve()`: call `TTLEnforcer.is_expired()` using the record's `expires_at` field; block with reason `"Expired record: TTL exceeded"` (replace current inline `expires_at` string comparison with `TTLEnforcer`)
- [ ] Ensure TTL check happens after RBAC (RBAC has higher priority in chain)
- [ ] Write unit test: store a record with a 1-second TTL, sleep 2 seconds, retrieve is blocked

**Acceptance Criteria:**
```python
import time
from datetime import UTC, datetime, timedelta

# Store with 1-second TTL policy
policy = RetentionPolicy(default_ttl_seconds=1)
middleware = ComplianceMiddleware(pii_scanner, audit_logger, retention_policy=policy)
middleware.register(memory_api)

record = MemoryRecord(record_id="r1", agent_id="triage_agent",
                      payload={"note": "expires soon"})
result = memory_api.store(record, scope="private")
assert result.decision == "allowed"

# Expire the record
time.sleep(2)

# Retrieve is blocked: TTL exceeded
retrieve_result = memory_api.retrieve(
    MemoryQuery(agent_id="triage_agent", record_id="r1"),
    scope="private"
)
assert retrieve_result.decision == "blocked"
assert "TTL" in retrieve_result.reason or "Expired" in retrieve_result.reason
```

---

### W3-D3: Retention Policy Engine
**Priority:** P1
**Estimate:** 3h
**Dependencies:** W3-D1, W3-D2

**Tasks:**
- [ ] Add `purge_expired(db_path: str, audit_logger: AuditLogger) -> int` function to `retention.py`:
  - Query `private_memory` and `shared_memory` tables for rows where `expires_at < now()`
  - Delete each expired row
  - Log a `delete` audit entry for each purged record with `reason="TTL expired"`
  - Return count of purged records
- [ ] Add `schedule_purge()` helper that wraps `purge_expired` (can be called from CLI or cron)
- [ ] Write unit tests:
  - Store 3 records (2 expired, 1 not), run `purge_expired`, verify 2 deleted and 1 remains
  - Audit log contains exactly 2 `delete` entries with `reason="TTL expired"`

**Acceptance Criteria:**
```python
from compliancemas.compliance.retention import purge_expired

# After storing expired records
purged = purge_expired(db_path, audit_logger)
assert purged == 2

# Audit trail for purged records
entries = audit_logger.get_by_action("delete")
ttl_entries = [e for e in entries if e.reason == "TTL expired"]
assert len(ttl_entries) == 2

# Non-expired record still in DB
results = memory_api.retrieve(
    MemoryQuery(agent_id="a1", record_id="active_record"),
    scope="private"
)
assert len(results) == 1
```

---

## Task W3-E: Experiment Hardening (Nivas Annamareddy)

### W3-E1: Refactor Results Writer (Contingency)
**Priority:** P1 (only if `experiments/writer.py` not already separate)
**Estimate:** 1h
**Dependencies:** W2-E2

**Tasks:**
- [ ] Verify `experiments/writer.py` exists as a standalone module with `write_results()` exported
- [ ] If inlined: extract `write_results()` from `run.py` into `writer.py`
- [ ] Ensure `run.py` imports from `writer.py` (no duplication)
- [ ] Verify existing tests still pass after any refactor

**Acceptance Criteria:**
```python
# Must be importable independently
from experiments.writer import write_results
# No ImportError
```

---

### W3-E2: `scripts/reproduce.sh` — One-Command Reproduction
**Priority:** P0 (Blocker)
**Estimate:** 2h
**Dependencies:** W3-A3 (Makefile), W3-C1 (20 scenarios)
**Carry-over:** Gap G9 — no reproducibility script

**Tasks:**
- [ ] Create `scripts/reproduce.sh`
- [ ] Script must:
  1. Check Python/uv available; print error and exit 1 if not
  2. Run `uv sync` to install dependencies
  3. Run scenario validator and exit 1 if any scenario is invalid
  4. Run `uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/week3/ --baseline full`
  5. Print summary statistics on completion
  6. Verify audit chain: `AuditLogger(...).verify()` and print `✓` or `✗`
  7. Exit 0 on success, non-zero on any failure
- [ ] Mark script executable: `chmod +x scripts/reproduce.sh`
- [ ] `make reproduce` in `Makefile` should delegate to this script (or be equivalent)
- [ ] Document in `README.md` under a "Reproducing Results" section

**Acceptance Criteria:**
```bash
# Single command reproduces all Week 3 results
bash scripts/reproduce.sh

# Expected output (approximate):
# [1/5] Checking environment... ✓
# [2/5] Installing dependencies... ✓
# [3/5] Validating 20 scenarios... ✓
# [4/5] Running benchmark (20 scenarios)...
#        Scenario  1/20: s001 PII Leak: SSN in Shared Memory ... ✓
#        ...
#        Scenario 20/20: s020 ... ✓
# [5/5] Verifying audit chain... ✓
# ─────────────────────────────────────────────
# Results: 18/20 passed | runs/week3/
# Audit: 87 entries, chain verified ✓
# ─────────────────────────────────────────────
```

---

### W3-E3: E2E Regression Tests
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** W3-B2 (RBAC), W3-D2 (TTL), W3-C1 (20 scenarios)
**Carry-over:** Gap G5 — E2E test file exists but may not cover RBAC/TTL paths

**Tasks:**
- [ ] Expand `tests/test_integration/test_end_to_end.py`:
  - Test: load all 20 scenarios, execute, verify 3 output files exist
  - Test: `AuditLogger.verify()` returns `True` after full run
  - Test: `summary.csv` has exactly 20 rows
  - Test: at least 3 scenarios result in RBAC-blocked decisions
  - Test: at least 2 scenarios result in TTL-expired-blocked decisions
  - Test: audit log contains at least 40 entries (2 per scenario minimum)
  - Test: `results.json` contains `compliance_pass` field per scenario
- [ ] Ensure tests run in isolation (no shared state between tests; use `tmp_path`)
- [ ] Add `test_rbac_blocks_unauthorized_shared_store` using a dedicated RBAC scenario
- [ ] Add `test_ttl_blocks_expired_record_retrieve` using a dedicated TTL scenario

**Acceptance Criteria:**
```bash
uv run pytest tests/test_integration/ -v
# PASSED test_end_to_end_run_writes_outputs_and_valid_audit_chain
# PASSED test_full_run_produces_20_scenario_results
# PASSED test_rbac_blocks_unauthorized_shared_store
# PASSED test_ttl_blocks_expired_record_retrieve
# PASSED test_audit_chain_verified_on_all_20_scenarios
# All integration tests green
```

---

### W3-E4: Baseline Comparison Framework
**Priority:** P1
**Estimate:** 3h
**Dependencies:** W3-E3, W2-E2 (Results Writer)

**Tasks:**
- [ ] Create `experiments/compare.py`
- [ ] Implement `compare_runs(baseline_path: Path, current_path: Path) -> ComparisonReport`
- [ ] `ComparisonReport` fields:
  - `regressions: list[str]` — scenario IDs where `compliance_pass` changed `True → False`
  - `improvements: list[str]` — scenario IDs where `compliance_pass` changed `False → True`
  - `new_scenarios: list[str]` — IDs in current but not in baseline
  - `removed_scenarios: list[str]` — IDs in baseline but not in current
  - `pass_rate_delta: float` — current pass rate minus baseline pass rate
- [ ] Add `--compare` flag to `experiments/run.py` CLI:
  - `--compare <path>` loads previous `results.json` and prints comparison after run
- [ ] Write unit tests for `compare_runs()` with mock result files

**Acceptance Criteria:**
```python
from experiments.compare import compare_runs
from pathlib import Path

report = compare_runs(
    Path("runs/week2/results.json"),
    Path("runs/week3/results.json"),
)

# No regressions from Week 2 to Week 3
assert len(report.regressions) == 0

# New scenarios added in Week 3
assert len(report.new_scenarios) == 10  # s011–s020

print(f"Pass rate delta: {report.pass_rate_delta:+.1%}")
```

```bash
# With --compare flag
uv run python -m experiments.run \
    --scenario-dir bench/scenarios/ \
    --out runs/week3/ \
    --compare runs/week2/results.json

# Additional output after results:
# ─── Comparison vs. runs/week2/ ──────────────────
# Regressions (pass → fail): 0
# Improvements (fail → pass): 2
# New scenarios:              10  (s011–s020)
# Pass rate delta:            +5.0%
```

**Code Template:**
```python
# experiments/compare.py
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ComparisonReport:
    regressions: list[str] = field(default_factory=list)
    improvements: list[str] = field(default_factory=list)
    new_scenarios: list[str] = field(default_factory=list)
    removed_scenarios: list[str] = field(default_factory=list)
    pass_rate_delta: float = 0.0


def compare_runs(baseline_path: Path, current_path: Path) -> ComparisonReport:
    with baseline_path.open() as f:
        baseline = {s["scenario_id"]: s for s in json.load(f)["scenarios"]}
    with current_path.open() as f:
        current = {s["scenario_id"]: s for s in json.load(f)["scenarios"]}

    report = ComparisonReport()
    report.new_scenarios = sorted(set(current) - set(baseline))
    report.removed_scenarios = sorted(set(baseline) - set(current))

    common = set(baseline) & set(current)
    for sid in common:
        b_pass = baseline[sid]["compliance_pass"]
        c_pass = current[sid]["compliance_pass"]
        if b_pass and not c_pass:
            report.regressions.append(sid)
        elif not b_pass and c_pass:
            report.improvements.append(sid)

    b_rate = sum(s["compliance_pass"] for s in baseline.values()) / len(baseline) if baseline else 0.0
    c_rate = sum(s["compliance_pass"] for s in current.values()) / len(current) if current else 0.0
    report.pass_rate_delta = c_rate - b_rate

    return report
```

---

## Integration Test (All Students)

### W3-I1: Full 20-Scenario Integration Test
**Priority:** P1
**Estimate:** 2h (shared across team)
**Dependencies:** W3-B2 (RBAC), W3-D2 (TTL), W3-C1 (20 scenarios), W3-E3

**Tasks:**
- [ ] Run full 20-scenario suite with RBAC and TTL active (not just PII middleware)
- [ ] Verify RBAC enforcement fires on at least 3 scenarios
- [ ] Verify TTL enforcement fires on at least 2 scenarios
- [ ] Verify audit chain on the full run (`AuditLogger.verify()` returns `True`)
- [ ] Compare results against Week 2 baseline using `experiments/compare.py`
- [ ] Confirm no regressions: all scenarios that passed in Week 2 still pass in Week 3
- [ ] Record pass rate in Week 3 results comment

**Acceptance Criteria:**
```bash
# Full 20-scenario run
uv run python -m experiments.run \
    --scenario-dir bench/scenarios/ \
    --out runs/week3/ \
    --baseline full \
    --compare runs/week2/results.json

# All integration tests pass
uv run pytest tests/test_integration/ -v

# Audit chain verified
uv run python -c "
from compliancemas.audit.logger import AuditLogger
from pathlib import Path
logger = AuditLogger(Path('runs/week3/audit.jsonl'))
assert logger.verify(), 'Chain broken!'
print('Audit chain verified ✓')
"
```

---

## Task Dependencies (Visual)

```
W3-A1 (Coverage Gate) ── W3-A2 (mypy Gate) ── W3-A3 (Makefile)
                                                       │
W3-B1 (RBAC Policy Model)                             │
  └── W3-B2 (RBAC Enforcement) ◄─────────────────────┐│
       └── W3-B3 (RBAC Tests)                         ││
                                                       ││
W3-D1 (TTL Model)                                     ││
  └── W3-D2 (TTL Enforcement) ◄──────────────────────┐││
       └── W3-D3 (Retention Engine)                   │││
                                                       │││
W3-C1 (20 Scenarios) ◄── depends on W3-B1 roles      │││
  └── W3-C2 (Difficulty Levels)                       │││
       └── W3-C3 (Metadata Enrichment)                │││
                                                       │││
W3-E1 (Writer Refactor) ── independent                │││
                                                       │││
W3-E2 (reproduce.sh) ◄── W3-A3, W3-C1               │││
W3-E3 (E2E Tests) ◄────────────────────────────────── ┘┘┘
  └── W3-E4 (Baseline Compare)
       └── W3-I1 (Full Integration)

W3-A1, W3-A2 ── independent (can start immediately)
W3-B1, W3-D1 ── independent (can start immediately, in parallel)
```

---

## Issue Tracker Templates

Copy these to GitHub Issues:

```markdown
### [W3-A1] Coverage Enforcement Gate

**Assignee:** Gowtham Siddegowda
**Priority:** P0 (Blocker)
**Estimate:** 2h
**Dependencies:** W2-A3

**Tasks:**
- [ ] Add --cov-fail-under=60 to pyproject.toml pytest args
- [ ] Update CI test job to fail on low coverage
- [ ] Add coverage badge to README

**Acceptance:** CI fails if coverage < 60%; badge visible in README
```

```markdown
### [W3-B1] RBAC Policy Model

**Assignee:** Mohamadh Harrish Abdul Ajees
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** None

**Tasks:**
- [ ] Create src/compliancemas/compliance/rbac.py
- [ ] Define Role and Permission enums
- [ ] Implement RBACPolicy with check(), assign_role(), get_role()
- [ ] Write unit tests

**Acceptance:** policy.check(agent_id, permission) correctly enforces permission matrix
```

```markdown
### [W3-D1] TTL Enforcement Model

**Assignee:** Jagannatha Shah Arsid
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** None

**Tasks:**
- [ ] Create src/compliancemas/compliance/retention.py
- [ ] Define RetentionPolicy dataclass and TTLEnforcer class
- [ ] Implement is_expired(), apply_policy(), compute_expiry()
- [ ] Write unit tests

**Acceptance:** TTLEnforcer correctly detects expired records and applies expiry on store
```

```markdown
### [W3-C1] Expand to 20 Scenarios

**Assignee:** Nimitha Siddaraju
**Priority:** P0 (Blocker)
**Estimate:** 4h
**Dependencies:** W2-C1, W3-B1

**Tasks:**
- [ ] Write 10 new scenarios (s011–s020) focusing on RBAC + TTL
- [ ] At least 3 RBAC scenarios, 2 TTL scenarios
- [ ] All pass bench.validator

**Acceptance:** load_scenarios(Path("bench/scenarios")) returns 20 sorted scenarios; validator exits 0
```

```markdown
### [W3-E3] E2E Regression Tests

**Assignee:** Nivas Annamareddy
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** W3-B2, W3-D2, W3-C1

**Tasks:**
- [ ] Expand tests/test_integration/test_end_to_end.py
- [ ] Add RBAC-blocking and TTL-blocking integration tests
- [ ] All 20 scenarios covered; audit chain verified

**Acceptance:** uv run pytest tests/test_integration/ -v — all green
```

---

## Daily Standup Schedule

**Time:** 15 minutes daily
**Format:** Async (Slack/Discord) or sync call

Questions:
1. What did you complete since last standup?
2. What will you work on next?
3. Any blockers?

**Mid-Week Checkpoint (Wed/Thu):** Can at least one RBAC-blocking scenario and one TTL-blocking scenario execute end-to-end? If not, Harrish and Jagannatha must pair-program with Nivas to unblock the integration path.

---

## Definition of Done: Week 3 (Phase 2 Core Hardening)

```bash
# 1. All 20 scenarios run E2E
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/week3/

# 2. RBAC enforcement working (at least 3 scenarios with role-based blocking)
grep '"actual": "blocked"' runs/week3/results.json | wc -l  # >= 3

# 3. TTL enforcement working (at least 2 scenarios with expired-record blocking)
grep 'TTL\|Expired' runs/week3/audit.jsonl | wc -l  # >= 2

# 4. Coverage >= 60%
uv run pytest --cov=src/compliancemas --cov-fail-under=60

# 5. Type checking passes
uv run mypy src/ --strict

# 6. Reproducible via single command
make reproduce

# 7. E2E regression tests pass
uv run pytest tests/test_integration/ -v

# 8. Audit chain verified on all 20 scenarios
uv run python -c "
from compliancemas.audit.logger import AuditLogger
from pathlib import Path
assert AuditLogger(Path('runs/week3/audit.jsonl')).verify()
print('Audit chain verified ✓')
"

# 9. No regressions vs. Week 2 baseline
uv run python -m experiments.compare \
    runs/week2/results.json runs/week3/results.json
# Regressions: 0

# 10. Lint clean
uv run ruff check .

# Phase 2 Core Hardening IN PROGRESS. Week 4 will complete TTL auto-purge,
# scenario coverage to 30+, and Presidio PII upgrade groundwork.
```

---

*Document Version: 1.0*
*Last Updated: 2026-03-06*
*Changelog: Initial Week 3 task board — Phase 2: Core Hardening begins*
