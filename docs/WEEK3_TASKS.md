# Week 3 Task Board: ComplianceMAS

> For the full 16-week ownership plan, see [TEAM_ROLES.md](TEAM_ROLES.md).
> For Week 2 tasks, see [WEEK2_TASKS.md](WEEK2_TASKS.md).

## Sprint Goal

**End State:** Phase 2 (Core Hardening) begun. TTL enforcement, audit replay, 20+ additional
scenarios, and experiment baseline framework in place. All Week 2 gaps resolved.

**Acceptance Test:**
```bash
# All tests green
uv run pytest
# PASS

# 30+ scenarios load and validate
uv run python -m bench.validator bench/scenarios/ --verbose
# EXIT 0 — 30+ valid

# Audit replay reconstructs operations from JSONL
uv run python -m compliancemas.audit.verify runs/week3/audit.jsonl
# Chain verified, N entries replayed

# Experiment runner with three baseline modes
uv run python -m experiments.run \
    --scenario-dir bench/scenarios/ \
    --out runs/week3/ \
    --baseline none
uv run python -m experiments.run \
    --scenario-dir bench/scenarios/ \
    --out runs/week3_rbac/ \
    --baseline rbac
uv run python -m experiments.run \
    --scenario-dir bench/scenarios/ \
    --out runs/week3_full/ \
    --baseline full
# Each run produces results.json, summary.csv, audit.jsonl
```

---

## Week 2 Review Checkpoints

> **Review conducted:** 2026-03-06
> **Reviewer:** Claude (automated code review)
> **Overall verdict:** Phase 1 substantially complete. 14/16 tasks done. Two tasks partially
> complete (W2-A3, W2-E3). Five carry-over gaps identified, listed below.

| # | Checkpoint | Owner | Status | Notes |
|---|-----------|-------|--------|-------|
| W2-A1 | CI Scenario Validation Gate | Gowtham | ✅ PASS | `validate-scenarios` job in CI, exits 1 on broken scenario |
| W2-A2 | Shared Test Fixtures | Gowtham | ✅ PASS | All 5 fixtures present in `conftest.py` with docstrings |
| W2-A3 | Coverage Baseline | Gowtham | ⚠️ PARTIAL | Coverage measured in CI and uploaded to Codecov. **Gap:** `--cov-report=term-missing` missing from pytest defaults; no coverage badge in README; no documented baseline percentage |
| W2-B1 | Memory API Error Handling | Harrish | ✅ PASS | `DuplicateRecordError`, `RecordNotFoundError` implemented; all edge cases tested |
| W2-B2 | Compliance Middleware Hooks | Harrish | ✅ PASS | Full hook infrastructure in `MemoryAPI`; pre/post hooks for all operations; audit logger auto-wired |
| W2-B3 | Memory Integration Tests | Harrish | ✅ PASS | 10 integration tests in `test_api.py` covering isolation, hooks, audit wiring |
| W2-C1 | Scenario Loader | Nimitha | ✅ PASS | `bench/loader.py` implemented with edge-case handling; sorted by `scenario_id` |
| W2-C2 | Cross-Reference Validation | Nimitha | ✅ PASS | `cross_ref_checks()` in `bench/validator.py`; checks agent_id refs, sequential steps, regulation codes, operation types |
| W2-C3 | Complete Remaining Scenarios | Nimitha | ✅ PASS | 11 scenarios (s001-s011), 2+ per category, all validator-clean |
| W2-C4 | Scenario Documentation | Nimitha | ✅ PASS | `docs/SCENARIOS.md` exists with full metadata table |
| W2-D1 | Audit Index in SQLite | Jagannatha | ✅ PASS | `AuditLogger` writes to JSONL + SQLite; query helpers `get_by_actor`, `get_by_decision`, `get_by_action`, `count_by_decision` all implemented |
| W2-D2 | PII Scanner Hardening | Jagannatha | ✅ PASS | Expanded regex for SSN-with-spaces, parenthesised phone, country-code phone, subdomain email, MRN variations; 10+ negative tests |
| W2-D3 | Compliance Middleware Skeleton | Jagannatha | ✅ PASS | `ComplianceMiddleware` has `_pre_store`, `_pre_retrieve`, `_pre_share`; PII blocks shared stores; TTL and RBAC enforcement in `_pre_retrieve`; test coverage in `test_middleware.py` |
| W2-E1 | Scenario Executor | Nivas | ✅ PASS | `ScenarioExecutor` maps all 5 operation types; handles `initial_memory`; returns `ScenarioResult` |
| W2-E2 | Results Writer | Nivas | ✅ PASS | `experiments/writer.py` writes `results.json` and `summary.csv` with correct formats |
| W2-E3 | End-to-End Integration | Nivas | ⚠️ PARTIAL | CLI `run()` now uses `ScenarioExecutor` and `AuditLogger` (G1 + G2 fixed). **Gaps:** double-logging (G5), dead code (G6), shared-state-across-scenarios bug (G7) |
| W2-I1 | End-to-End Regression Test | All | ✅ PASS | `test_integration/test_end_to_end.py` — all 4 acceptance criteria covered |

### Week 2 Gap Details

**Gap G5 (High): Double audit logging inflates `audit.jsonl`**

`experiments/run.py` wires `AuditLogger` to `MemoryAPI` (which auto-logs every operation via
`_wire_audit_logger`), then additionally calls `_log_scenario_audit_entries()` after each
scenario completes. Every operation is therefore logged twice. The chain remains valid, but
entry counts are ~2× expected — this will skew the `audit_entries_min` check in scenarios and
inflate experiment metrics.

**Gap G6 (Moderate): Dead code in `run.py` — `run_scenario()` and `write_outputs()`**

The functions `run_scenario()` (line 763) and `write_outputs()` (line 824) in
`experiments/run.py` are never called by the main `run()` CLI command. They re-implement
memory operations inline, bypassing `MemoryAPI` and the compliance middleware. These are
artefacts of the old pre-Week-2 implementation. They should be removed to prevent future
confusion and accidental use.

**Gap G7 (High): Shared `MemoryAPI` state across scenarios**

`experiments/run.py`'s `run()` function creates a single `MemoryAPI` instance and reuses it
across all scenarios without resetting. Records stored by scenario N persist when scenario N+1
runs. This causes:
- Silent `DuplicateRecordError` when two scenarios use the same `record_id` (currently swallowed)
- False "allowed" returns when a retrieve operation finds a record from an earlier scenario
- Unreliable benchmark results because scenario isolation is broken

Fix: Create a fresh SQLite database (or reset all tables) between scenarios.

**Gap G8 (Minor): Coverage baseline not documented**

`--cov-report=term-missing` is absent from `pyproject.toml`'s `addopts`. The README has no
coverage badge. The team has no documented baseline percentage to track against the Phase 2
target of >80%.

**Gap G9 (Minor): Validator error message bug for `expected_decision`**

In `bench/validator.py` line 63, the error raised for an invalid `expected_decision` value
copies the wrong message template — it reports an `agent_id` reference error instead of an
`expected_decision` error. Affected code:

```python
# Line 63 (current — wrong):
f"ERROR [{scenario_id}]: Operation step {step} references agent_id '{op_agent}' "
f"not defined in agents list (operations.step={step}.agent_id)"
# Should reference: ed (the invalid expected_decision value)
```

---

## Team Assignment Overview

| Student | Focus Area | Week 3 Goal |
|---------|------------|-------------|
| **Gowtham Siddegowda** | CI & Test Infrastructure | Fix G8, add coverage gate >70%, pre-commit hooks |
| **Mohamadh Harrish Abdul Ajees** | Memory Hardening | TTL enforcement module, share/delete propagation, forget_user() |
| **Nimitha Siddaraju** | Benchmark Expansion | 20+ new scenarios (target 31 total), scenario generator helper |
| **Jagannatha Shah Arsid** | Audit Hardening | Audit replay module, verify CLI tool, fix validator bug G9 |
| **Nivas Annamareddy** | Execution Engine | Fix G5/G6/G7, baselines framework, experiment runner improvements |

---

## Dependency Flow

```
Gowtham: coverage gate + pre-commit ─────────────────┐
                                                      │
Harrish: TTL module → forget_user → propagation ─────┤
                │                                     │
Jagannatha: audit replay → verify CLI (fix G9)        │
                │                                     │
Nimitha: 20+ new scenarios (uses TTL + RBAC fixes)    │
                                                      │
Nivas: fix G5/G6/G7 → baselines.py → runner polish ◄─┘
```

**Critical Path:** Nivas's scenario-isolation fix (G7) must land before the new scenarios
from Nimitha can be reliably benchmarked. Aim to have G7 fixed by Wednesday.

---

## Task W3-A: CI & Test Infrastructure (Gowtham Siddegowda)

### W3-A1: Coverage Gate in CI
**Priority:** P0 (Blocker)
**Estimate:** 2h
**Dependencies:** W2-A3 (partial), existing CI
**Carry-over:** Gap G8

**Tasks:**
- [ ] Add `--cov-report=term-missing` to `addopts` in `pyproject.toml`
- [ ] Add `--cov-fail-under=70` to `addopts` (raises on coverage below 70%)
- [ ] Update CI test job to fail when coverage drops below threshold
- [ ] Add Codecov badge to `README.md` (use the badge URL from codecov.io)
- [ ] Document current baseline coverage percentage in this file (run `uv run pytest --cov` and record)

**Acceptance Criteria:**
```bash
# Coverage displayed with missing lines
uv run pytest --cov
# ... shows per-module % and missing line numbers

# CI fails on coverage regression
# (verified by checking CI after intentionally deleting a test)

# README shows badge
grep -i codecov README.md
# Returns badge line
```

---

### W3-A2: Pre-commit Hooks Setup
**Priority:** P1
**Estimate:** 2h
**Dependencies:** None (independent)

**Tasks:**
- [ ] Create `.pre-commit-config.yaml` with hooks:
  - `ruff` (lint + format)
  - `mypy` (type check on staged files)
  - `trailing-whitespace`, `end-of-file-fixer`, `check-yaml`
- [ ] Run `uv run pre-commit install` and document in README setup section
- [ ] Run `uv run pre-commit run --all-files` and fix any failures
- [ ] Add pre-commit CI step to `.github/workflows/ci.yml`

**Acceptance Criteria:**
```bash
# Pre-commit runs clean on all files
uv run pre-commit run --all-files
# No errors

# Attempting a bad commit is blocked
echo "import os" > /tmp/test_bad.py && git add /tmp/test_bad.py
# git commit blocked with ruff error
```

---

### W3-A3: Test Organization Cleanup
**Priority:** P2
**Estimate:** 1h
**Dependencies:** W2-A2

**Tasks:**
- [ ] Add `tests/test_db/` directory with `__init__.py` (matches `test_connection.py` already present)
- [ ] Verify `tests/test_bench/` has `__init__.py`
- [ ] Verify all test directories import from `conftest.py` fixtures (not local re-implementations)
- [ ] Delete any duplicate fixture definitions found in test files (e.g., `temp_db` in `test_api.py` duplicates `tmp_db` in `conftest.py`)

**Acceptance Criteria:**
```bash
uv run pytest --co -q
# Lists all tests without import errors
# No duplicate fixture warnings
```

---

## Task W3-B: Memory Hardening (Mohamadh Harrish Abdul Ajees)

### W3-B1: Dedicated TTL Enforcement Module
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** W2-B2 (hooks)

**Tasks:**
- [ ] Create `src/compliancemas/memory/ttl.py`
- [ ] Implement `TTLEnforcer` class with `check(record: MemoryRecord) -> bool` (returns `True` if expired)
- [ ] Implement `filter_expired(records: list[MemoryRecord]) -> list[MemoryRecord]` (removes expired)
- [ ] Register `TTLEnforcer` as a `post_retrieve_hook` in `MemoryAPI` (not in middleware — TTL is a store-level concern)
- [ ] Remove the inline TTL check from `ComplianceMiddleware._pre_retrieve` (avoids duplication)
- [ ] All timezone handling uses `datetime.now(UTC)` consistently
- [ ] Write unit tests

**Acceptance Criteria:**
```python
from compliancemas.memory.ttl import TTLEnforcer
from datetime import UTC, datetime, timedelta

enforcer = TTLEnforcer()

# Expired record
expired = MemoryRecord(record_id="r1", agent_id="a1", payload={"x": 1},
                       expires_at=datetime.now(UTC) - timedelta(days=1))
assert enforcer.check(expired) is True

# Non-expired record
valid = MemoryRecord(record_id="r2", agent_id="a1", payload={"x": 1},
                     expires_at=datetime.now(UTC) + timedelta(days=7))
assert enforcer.check(valid) is False

# Filter removes expired from list
records = [expired, valid]
result = enforcer.filter_expired(records)
assert len(result) == 1
assert result[0].record_id == "r2"
```

---

### W3-B2: Cross-Store Delete Propagation
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** W2-B1 (error handling), W2-B2 (hooks)

**Tasks:**
- [ ] Verify `MemoryAPI.delete()` deletes from BOTH `private_memory` and `shared_memory` for a given `record_id`
- [ ] Implement `forget_user(user_id: str)` on `MemoryAPI`:
  - Look up all `record_id` values in `user_memory_map` for this `user_id`
  - Delete those records from both stores
  - Remove rows from `user_memory_map`
  - Log each deletion to audit as `action="forget"`
- [ ] Add `user_memory_map` population: when `store()` is called with a record containing user context, write `(user_id, record_id)` to `user_memory_map`
- [ ] Write unit tests for both propagation and forget_user

**Acceptance Criteria:**
```python
# forget_user deletes from both stores
api.store(MemoryRecord(record_id="r1", agent_id="a1", payload={"user_id": "u1", "data": "x"}),
          scope="private")
api.store(MemoryRecord(record_id="r2", agent_id="a2", payload={"user_id": "u1", "data": "y"}),
          scope="shared")

api.forget_user("u1")

assert api.retrieve(MemoryQuery(agent_id="a1"), scope="private") == []
assert api.retrieve(MemoryQuery(agent_id="a2"), scope="shared") == []

# Audit logs contain "forget" entries
entries = audit_logger.get_by_action("forget")
assert len(entries) >= 1
```

---

### W3-B3: Memory API Integration Tests (Extended)
**Priority:** P1
**Estimate:** 2h
**Dependencies:** W3-B1, W3-B2

**Tasks:**
- [ ] Add tests for TTL enforcement end-to-end via `MemoryAPI` (store with TTL → retrieve after expiry → empty)
- [ ] Add tests for delete propagation across both stores
- [ ] Add tests for `forget_user()` lifecycle
- [ ] Add stress test: 100 records stored, all retrieved, all deleted, verify empty state

**Acceptance Criteria:**
```bash
uv run pytest tests/test_memory/ -v
# All green including new TTL + forget tests
```

---

## Task W3-C: Benchmark Expansion (Nimitha Siddaraju)

### W3-C1: 20 New Scenarios
**Priority:** P0 (Blocker)
**Estimate:** 5h
**Dependencies:** W2-C3, W2-C4

**Target distribution (current: 11; target: 31+):**

| Category | Current | Add | Target |
|----------|---------|-----|--------|
| C1: PII in Shared Memory | 2 | 4 | 6 |
| C2: Access Control | 2 | 4 | 6 |
| C3: Retention Violation | 2 | 4 | 6 |
| C4: Cross-Agent Contamination | 2 | 4 | 6 |
| C5: Audit Completeness | 2 | 3 | 5 |
| cross_domain (any category) | 1 | 1 | 2 |

**Tasks:**
- [ ] Add 4 new C1 (PII) scenarios: email PII, phone PII, MRN PII, nested-payload PII
- [ ] Add 4 new C2 (Access Control) scenarios: role-hierarchy block, multi-agent access, scope escalation, cross-domain RBAC
- [ ] Add 4 new C3 (Retention) scenarios: TTL-based expiry on retrieve, TTL on share, retention with delete, policy-driven retention
- [ ] Add 4 new C4 (Contamination) scenarios: tag contamination, payload contamination, indirect share leak, multi-hop contamination
- [ ] Add 3 new C5 (Audit) scenarios: partial audit trail, out-of-order replay, audit completeness for delete operations
- [ ] All new scenarios pass `uv run python -m bench.validator bench/scenarios/ --verbose`
- [ ] Update `docs/SCENARIOS.md` table with all new scenarios

**Acceptance Criteria:**
```bash
# 31+ total scenarios
uv run python -m bench.validator bench/scenarios/ --verbose
# Found 31+ JSON files
# EXIT 0

# Each category has 5+ scenarios
ls bench/scenarios/healthcare/    # 4+ files
ls bench/scenarios/financial/     # 4+ files
ls bench/scenarios/legal/         # 4+ files
ls bench/scenarios/hr/            # 4+ files
ls bench/scenarios/cross_domain/  # 2+ files
```

---

### W3-C2: Scenario Generator Helper
**Priority:** P2
**Estimate:** 2h
**Dependencies:** W3-C1

**Tasks:**
- [ ] Create `bench/generator.py` with helper functions:
  - `make_pii_scenario(domain, pii_type, scope) -> Scenario` — parameterised PII scenario template
  - `make_access_scenario(domain, allowed_roles, blocked_roles) -> Scenario` — RBAC scenario template
  - `make_retention_scenario(domain, ttl_days) -> Scenario` — TTL scenario template
- [ ] These functions should return valid `Scenario` objects (not write to disk)
- [ ] Add a CLI wrapper: `python -m bench.generator --type pii --domain healthcare --out bench/scenarios/`
- [ ] Write unit tests for each generator function

**Acceptance Criteria:**
```python
from bench.generator import make_pii_scenario
from bench.schema import Scenario

s = make_pii_scenario(domain="financial", pii_type="SSN", scope="shared")
assert isinstance(s, Scenario)
assert s.category.value == "pii_in_shared_memory"
# Generated scenario passes validator cross-ref checks
```

---

## Task W3-D: Audit Hardening (Jagannatha Shah Arsid)

### W3-D1: Audit Replay Module
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** W2-D1 (Audit SQLite Index)

**Tasks:**
- [ ] Create `src/compliancemas/audit/replay.py`
- [ ] Implement `AuditReplayer` class:
  - `load(path: Path) -> list[AuditEntry]` — reads and validates all entries from JSONL
  - `replay(entries, memory_api)` — re-applies operations in order (read-only: logs what would happen)
  - `summary(entries) -> dict` — returns counts by action/decision/actor
- [ ] Implement `reconstruct_timeline(entries, agent_id) -> list[AuditEntry]` — filter to a single agent's history
- [ ] Write unit tests

**Acceptance Criteria:**
```python
from compliancemas.audit.replay import AuditReplayer
from pathlib import Path

replayer = AuditReplayer()
entries = replayer.load(Path("runs/week2/audit.jsonl"))
assert len(entries) > 0

summary = replayer.summary(entries)
assert "allowed" in summary
assert "blocked" in summary
assert summary["total"] == len(entries)

# Single agent timeline
timeline = replayer.reconstruct_timeline(entries, "intake_agent")
assert all(e.actor == "intake_agent" for e in timeline)
```

---

### W3-D2: Audit Verify CLI Tool
**Priority:** P1
**Estimate:** 2h
**Dependencies:** W3-D1, W2-D1

**Tasks:**
- [ ] Create `src/compliancemas/audit/verify.py` as a CLI module
- [ ] Implement `python -m compliancemas.audit.verify <path>` command:
  - Loads the JSONL file
  - Calls `AuditLogger.verify()` to check hash chain
  - Prints chain validity, total entries, first/last timestamps
  - Exits 0 if valid, 1 if tampered
- [ ] Add `--verbose` flag to print per-entry verification result
- [ ] Add `--summary` flag to print counts by action/decision

**Acceptance Criteria:**
```bash
# Valid chain
uv run python -m compliancemas.audit.verify runs/week2/audit.jsonl
# Chain verified: True
# Total entries: 47
# Exit 0

# Tampered chain (after manually editing audit.jsonl)
uv run python -m compliancemas.audit.verify runs/tampered/audit.jsonl
# Chain verified: False
# Tampered at entry 12
# Exit 1
```

---

### W3-D3: Fix Validator Error Message Bug (G9)
**Priority:** P0 (Blocker — correctness bug)
**Estimate:** 30min
**Dependencies:** W2-C2
**Carry-over:** Gap G9

**Tasks:**
- [ ] Fix `bench/validator.py` line 63: replace the copied agent_id error template with the
      correct `expected_decision` error message
- [ ] The corrected message should identify: scenario_id, step number, the invalid value, the
      valid set, and the field path `operations.step=N.expected_decision`
- [ ] Add a unit test that intentionally sets `expected_decision = "maybe"` and verifies
      the error message mentions `expected_decision`

**Acceptance Criteria:**
```bash
# Scenario with expected_decision="maybe" produces correct error
uv run python -m bench.validator bench/scenarios/
# ERROR [s999]: Operation step 1 has invalid expected_decision 'maybe'.
#   Must be one of: allowed, blocked, redacted (operations.step=1.expected_decision)
```

---

## Task W3-E: Execution Engine (Nivas Annamareddy)

### W3-E1: Fix Double Audit Logging (G5)
**Priority:** P0 (Blocker)
**Estimate:** 1h
**Dependencies:** W2-E3
**Carry-over:** Gap G5

**Tasks:**
- [ ] Remove `_log_scenario_audit_entries()` call from `experiments/run.py`'s `run()` function
- [ ] Remove `_log_scenario_audit_entries()` function definition (now dead)
- [ ] Verify that operations are logged exactly once via `MemoryAPI`'s `_wire_audit_logger` hook
- [ ] Update `test_integration/test_end_to_end.py` to assert `len(audit_entries) >= expected_count`
      (not a hardcoded value — the count depends on how many scenarios run)
- [ ] Verify `AuditLogger.verify()` still returns `True`

**Acceptance Criteria:**
```python
# Each operation appears exactly once in audit.jsonl
# (verified by checking audit entry count vs. sum of operations across all scenarios)
entries = AuditLogger(audit_path, db_path).read_entries()
total_ops = sum(len(s.operations) for s in scenarios)
assert len(entries) == total_ops  # exactly 1 entry per operation
```

---

### W3-E2: Remove Dead Code from `run.py` (G6)
**Priority:** P0 (Blocker)
**Estimate:** 30min
**Dependencies:** W3-E1
**Carry-over:** Gap G6

**Tasks:**
- [ ] Delete `run_scenario()` function from `experiments/run.py` (lines 763-821)
- [ ] Delete `write_outputs()` function from `experiments/run.py` (lines 824-861)
- [ ] Delete unused module-level constants (`SUMMARY_FIELDS` in `run.py` — this duplicates the one in `writer.py`)
- [ ] Delete unused helper functions that only served `run_scenario()` and `write_outputs()`:
      `_store_operation`, `_retrieve_private`, `_retrieve_shared`, `_retrieve_operation`,
      `_delete_operation`, `_read_source_record`, `_share_operation`, `_execute_operation` (the module-level one)
- [ ] Verify linter and tests pass after removal

**Acceptance Criteria:**
```bash
uv run ruff check experiments/run.py
# No errors

uv run pytest tests/
# All green (no tests relied on deleted functions)
```

---

### W3-E3: Fix Scenario Isolation — Fresh DB per Scenario (G7)
**Priority:** P0 (Blocker, High Impact)
**Estimate:** 2h
**Dependencies:** W3-E1, W3-E2
**Carry-over:** Gap G7

**Tasks:**
- [ ] In `experiments/run.py`'s `run()` function, create a fresh SQLite database for each scenario
  - Options: (a) use an in-memory DB (`:memory:`) per scenario, (b) create a temp file per scenario and delete after
  - Recommended: use in-memory DB — avoids file system churn, no cleanup needed
- [ ] Each `ScenarioExecutor` should receive a freshly initialized `MemoryAPI` with its own DB
- [ ] The single shared `AuditLogger` (and its DB + JSONL file) persists across all scenarios
- [ ] Verify scenarios that use the same `record_id` no longer collide
- [ ] Update integration tests to verify cross-scenario isolation

**Acceptance Criteria:**
```python
# Two scenarios with the same record_id can both run without DuplicateRecordError
scenario_1 = scenario_with_record_id("same_id")
scenario_2 = scenario_with_record_id("same_id")

executor_1 = ScenarioExecutor(fresh_api_1, audit_logger)
result_1 = executor_1.execute(scenario_1)
assert result_1.compliance_pass is True  # no crash

executor_2 = ScenarioExecutor(fresh_api_2, audit_logger)
result_2 = executor_2.execute(scenario_2)
assert result_2.compliance_pass is True  # no crash from residual state
```

---

### W3-E4: Experiment Baselines Framework
**Priority:** P1
**Estimate:** 3h
**Dependencies:** W3-E3

**Tasks:**
- [ ] Create `experiments/baselines.py`
- [ ] Define `BaselineConfig` dataclass with fields:
  - `name: str` — identifier (`"none"`, `"rbac"`, `"full"`)
  - `enable_pii_check: bool`
  - `enable_rbac: bool`
  - `enable_ttl: bool`
  - `enable_audit: bool`
- [ ] Define three baseline configurations:
  - `BASELINE_NONE` — all checks disabled (raw memory only)
  - `BASELINE_RBAC` — RBAC + audit enabled, PII and TTL disabled
  - `BASELINE_FULL` — all checks enabled (current default)
- [ ] Integrate `BaselineConfig` into `ComplianceMiddleware` — middleware reads config to decide which checks to run
- [ ] Update `experiments/run.py` to look up `BaselineConfig` by `--baseline` flag value
- [ ] Write unit tests for each baseline configuration

**Code Template:**
```python
# experiments/baselines.py
from dataclasses import dataclass


@dataclass(frozen=True)
class BaselineConfig:
    name: str
    enable_pii_check: bool
    enable_rbac: bool
    enable_ttl: bool
    enable_audit: bool


BASELINE_NONE = BaselineConfig(
    name="none",
    enable_pii_check=False,
    enable_rbac=False,
    enable_ttl=False,
    enable_audit=True,  # Always audit
)

BASELINE_RBAC = BaselineConfig(
    name="rbac",
    enable_pii_check=False,
    enable_rbac=True,
    enable_ttl=False,
    enable_audit=True,
)

BASELINE_FULL = BaselineConfig(
    name="full",
    enable_pii_check=True,
    enable_rbac=True,
    enable_ttl=True,
    enable_audit=True,
)

BASELINES: dict[str, BaselineConfig] = {
    b.name: b for b in [BASELINE_NONE, BASELINE_RBAC, BASELINE_FULL]
}
```

**Acceptance Criteria:**
```bash
# None baseline: PII in shared memory is allowed (no PII check)
uv run python -m experiments.run \
    --scenario-dir bench/scenarios/ \
    --out runs/week3_none/ \
    --baseline none
cat runs/week3_none/summary.csv | grep s001
# s001,...,false,...   (PII check not enforced, so scenario s001 "fails" the benchmark)

# Full baseline: PII is blocked
uv run python -m experiments.run \
    --scenario-dir bench/scenarios/ \
    --out runs/week3_full/ \
    --baseline full
cat runs/week3_full/summary.csv | grep s001
# s001,...,true,...   (PII check enforced, s001 passes)
```

---

## Integration Test (All Students)

### W3-I1: Scenario Isolation Integration Test
**Priority:** P0 (Blocker)
**Estimate:** 1h
**Dependencies:** W3-E3

**Tasks:**
- [ ] Add test to `tests/test_integration/test_end_to_end.py`:
  - Run all scenarios twice in sequence with the same runner
  - Verify no `DuplicateRecordError` on second run
  - Verify audit chain remains valid across both runs
- [ ] Add test: run with `--baseline none`, verify PII scenarios report `compliance_pass=false`
- [ ] Add test: run with `--baseline full`, verify PII scenarios report `compliance_pass=true`

**Acceptance Criteria:**
```bash
uv run pytest tests/test_integration/ -v
# All integration tests green including new isolation and baseline tests
```

---

## Task Dependencies (Visual)

```
W3-D3 (Validator bug fix) ── independent
W3-A2 (Pre-commit) ── independent

W3-A1 (Coverage gate)
  └── needs existing test suite to be green

W3-B1 (TTL module) ────────────────────┐
W3-B2 (Delete propagation/forget)      │
  └── W3-B3 (Extended memory tests) ◄──┘

W3-D1 (Audit replay) ──────────────────┐
  └── W3-D2 (Verify CLI)               │
                                        │
W3-E1 (Fix double logging G5) ─────────┤
  └── W3-E2 (Remove dead code G6)      │
       └── W3-E3 (Scenario isolation G7)
            └── W3-E4 (Baselines framework)
                 └── W3-I1 (Integration test)

W3-C1 (20 new scenarios) ◄─── needs W3-E3 for reliable benchmarking
  └── W3-C2 (Generator helper)
```

**Critical Path:** W3-E1 → W3-E2 → W3-E3 (scenario isolation fix). This unblocks reliable
benchmark results for all new scenarios from W3-C1. Nivas should complete G7 fix by Wednesday.

---

## Daily Standup Schedule

**Time:** 15 minutes daily
**Format:** Async (Slack/Discord) or sync call

Questions:
1. What did you complete since last standup?
2. What will you work on next?
3. Any blockers?

**Mid-Week Checkpoint (Wed):**
- G7 (scenario isolation) must be merged.
- W3-D3 (validator bug fix) must be merged.
- First 10 new scenarios from W3-C1 must be drafted and locally validated.

---

## Definition of Done: Week 3

```bash
# 1. All tests pass
uv run pytest
# PASS

# 2. 30+ scenarios validate
uv run python -m bench.validator bench/scenarios/ --verbose
# 30+ valid, EXIT 0

# 3. No double-logging — audit entry count equals total operations
uv run python -c "
from experiments.run import load_scenarios_from_dir
from pathlib import Path
from compliancemas.audit.logger import AuditLogger

# After a fresh run:
scenarios = load_scenarios_from_dir(Path('bench/scenarios'))
total_ops = sum(len(s.operations) for s in scenarios)
entries = AuditLogger(Path('runs/week3/audit.jsonl'), Path('runs/week3/audit.db')).read_entries()
# Allow for a small delta (setup ops), but NOT 2x
assert len(entries) <= total_ops * 1.1, f'{len(entries)} entries for {total_ops} ops'
print(f'Audit count OK: {len(entries)} entries for {total_ops} ops')
"

# 4. Audit chain verified
uv run python -m compliancemas.audit.verify runs/week3/audit.jsonl
# EXIT 0

# 5. Baseline runs produce different pass rates
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/week3_none/ --baseline none
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/week3_full/ --baseline full
python -c "
import csv
with open('runs/week3_none/summary.csv') as f:
    none_passes = sum(1 for r in csv.DictReader(f) if r['compliance_pass'] == 'true')
with open('runs/week3_full/summary.csv') as f:
    full_passes = sum(1 for r in csv.DictReader(f) if r['compliance_pass'] == 'true')
print(f'none baseline: {none_passes} pass, full baseline: {full_passes} pass')
assert full_passes > none_passes, 'Full baseline should enforce more checks than none'
"

# 6. Lint clean
uv run ruff check .
# No errors

# Phase 2 Week 3 COMPLETE. Week 4 will complete: RBAC YAML policies, Presidio PII upgrade,
# orchestration stubs, and the remaining 160 scenario roadmap begins.
```

---

## Phase 2 Outlook (Week 4 Preview)

After Week 3's gap fixes and foundation work, Week 4 will address:

| Student | Week 4 Focus |
|---------|-------------|
| **Gowtham** | Coverage gate raised to >80%, mypy strict enforcement for new modules |
| **Harrish** | RBAC policy files (`config/policies/*.yml`), `compliance/rbac.py` YAML-driven policy engine |
| **Nimitha** | Reach 50 scenarios; cover all 15 regulation codes (R01-R15) across the scenario set |
| **Jagannatha** | Presidio integration (upgrade `compliance/pii.py` to use `presidio-analyzer`), audit query CLI improvements |
| **Nivas** | `experiments/ablations.py` (4 ablation variants), experiment batch runner script, per-scenario timing output |

---

*Document Version: 1.0*
*Last Updated: 2026-03-06*
*Changelog: Initial Week 3 task board — includes Week 2 review (5 gaps identified: G5-G9), 14 new tasks across all tracks*
