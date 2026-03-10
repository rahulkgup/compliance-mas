# Week 4 Task Board: ComplianceMAS

> For the full 16-week ownership plan, see [TEAM_ROLES.md](TEAM_ROLES.md).
> For Week 3 tasks, see [WEEK3_TASKS.md](WEEK3_TASKS.md).

## Sprint Goal

**End State:** Phase 2 (Core Hardening) complete. All Week 3 carry-over gaps resolved,
baselines framework formalized, RBAC YAML policy engine scaffolded, Presidio PII upgrade begun,
50+ scenarios validated, and experiment runner producing reliable isolated results across all
three baseline modes.

**Acceptance Test:**
```bash
# All tests green with coverage ≥70%
uv run pytest --cov --cov-fail-under=70
# PASS

# 50+ scenarios load and validate
uv run python -m bench.validator bench/scenarios/ --verbose
# EXIT 0 — 50+ valid

# Audit replay and verify CLI work
uv run python -m compliancemas.audit.verify runs/week4/audit.jsonl
# Chain verified, N entries replayed

# Three baseline modes produce different pass rates, with scenario isolation
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/week4_none/ --baseline none
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/week4_full/ --baseline full
# none < full in compliance_pass count

# No double-logging: audit entries ≈ total operations (not 2×)
# Each scenario has an isolated DB (no DuplicateRecordError across scenarios)
```

---

## Week 3 Review Checkpoints

> **Review conducted:** 2026-03-10
> **Reviewer:** Claude (automated code review from git history)
> **Overall verdict:** 4/14 Week 3 tasks substantially complete. TTL enforcement and
> forget_user landed. Scenario isolation, dead code removal, double-logging fix, audit
> replay/verify, pre-commit setup, coverage gate, new scenarios, and baselines framework
> are all incomplete. 10 tasks carry forward as Week 4 work.

| # | Checkpoint | Owner | Status | Notes |
|---|-----------|-------|--------|-------|
| W3-A1 | Coverage Gate in CI | Gowtham | ❌ NOT DONE | `pyproject.toml` addopts still `"-v --tb=short"`; no `--cov-fail-under`, no `--cov-report=term-missing`; no README badge |
| W3-A2 | Pre-commit Hooks Setup | Gowtham | ❌ NOT DONE | `.pre-commit-config.yaml` does not exist |
| W3-A3 | Test Organization Cleanup | Gowtham | ❌ NOT DONE | `tests/test_db/__init__.py` does not exist |
| W3-B1 | TTL Enforcement Module | Harrish | ✅ DONE | `memory/ttl.py` with `TTLEnforcer` class; registered as `post_retrieve_hook` in `MemoryAPI`; TTL removed from middleware `_pre_retrieve` |
| W3-B2 | Cross-Store Delete + forget_user | Harrish | ✅ DONE | `forget_user()` implemented; `user_memory_map` populated on store; `_collect_delete_candidates` + cleanup added. **New gaps identified (G10-G14) — see below** |
| W3-B3 | Extended Memory Integration Tests | Harrish | ⚠️ PARTIAL | `test_ttl.py` added (366+ lines). Missing: stress test for 100-record lifecycle |
| W3-C1 | 20 New Scenarios | Nimitha | ❌ NOT DONE | Still 11 scenarios total (target was 31+). Zero new scenarios added |
| W3-C2 | Scenario Generator Helper | Nimitha | ❌ NOT DONE | `bench/generator.py` does not exist |
| W3-D1 | Audit Replay Module | Jagannatha | ❌ NOT DONE | `src/compliancemas/audit/replay.py` does not exist |
| W3-D2 | Audit Verify CLI Tool | Jagannatha | ❌ NOT DONE | `src/compliancemas/audit/verify.py` does not exist |
| W3-D3 | Fix Validator Bug G9 | Jagannatha | ❌ NOT DONE | `bench/validator.py:63` still has wrong error message (reports `agent_id` instead of `expected_decision`) |
| W3-E1 | Fix Double Audit Logging G5 | Nivas | ❌ NOT DONE | `_log_scenario_audit_entries()` still called at lines 954 and 963 of `experiments/run.py` |
| W3-E2 | Remove Dead Code G6 | Nivas | ❌ NOT DONE | `run_scenario()` (line 763), `write_outputs()` (line 824), `_store_operation` (line 192), `_retrieve_private` (line 242), `_execute_operation` (line 576) all still present |
| W3-E3 | Scenario Isolation G7 | Nivas | ❌ NOT DONE | Single `MemoryAPI` instance created at line 928 and reused across all scenarios. No fresh DB per scenario |
| W3-E4 | Baselines Framework | Nivas | ❌ NOT DONE | `experiments/baselines.py` does not exist. Baseline logic is inline in `run.py` via string checks |
| W3-I1 | Scenario Isolation Integration Test | All | ❌ NOT DONE | No isolation or baseline integration tests added |

### New Gaps Identified in Week 3 Code

**Gap G10 (High): `forget_user()` bypasses pre-delete hooks**

`MemoryAPI.forget_user()` deletes records directly via `sqlite3.connect()` instead of calling
`MemoryAPI.delete()`. This means compliance middleware pre-delete hooks are never fired, and
post-operation hooks (other than the manual `audit_logger.log()` call) are skipped. A compliance
rule that should block certain deletions would be silently circumvented.

**Gap G11 (Medium): RBAC role-based access is unenforceable**

`ComplianceMiddleware._pre_retrieve` (line 121) reads `allowed_roles` from `access_scope` but
cannot enforce it because the hook interface (`OperationContext`) does not carry `requester_role`.
If `allowed_agents` is empty but `allowed_roles` is set, access is denied to everyone except the
owner — even agents whose role should be permitted. This breaks scenarios that rely on role-based
access control.

**Gap G12 (Medium): Silent `except Exception: pass` blocks hide errors**

`_cleanup_user_map_for_deleted_records`, `_record_user_map`, `_init_user_memory_map` (in
`memory/api.py`) and `_pre_retrieve` (in `compliance/middleware.py`) all swallow exceptions
silently. Database errors, schema mismatches, or permission issues are invisible.

**Gap G13 (Low): `user_memory_map` only tracks `payload.user_id`**

`_record_user_map()` only fires if `record.payload["user_id"]` is a non-empty string. Records
that reference a user by other fields (e.g., `patient_id`, `customer_id`, `candidate_id`) are
not tracked. `forget_user()` will miss these records.

**Gap G14 (Low): `get_connection()` API change may break callers**

`db/connection.py:get_connection()` was changed from returning a `Connection` to being a
`@contextmanager` yielding a `Connection`. Any code calling `conn = get_connection(path)` without
a `with` statement will break silently. Verify all call sites.

---

## Team Assignment Overview

| Student | Focus Area | Week 4 Goal |
|---------|------------|-------------|
| **Gowtham Siddegowda** | CI & Test Infrastructure | Coverage gate ≥70%, pre-commit hooks, test organization cleanup |
| **Mohamadh Harrish Abdul Ajees** | Memory Hardening + RBAC Foundation | Fix G10/G11, RBAC policy file scaffolding, `requester_role` in hook context |
| **Nimitha Siddaraju** | Benchmark Expansion | 40 new scenarios (target 51 total), scenario generator helper |
| **Jagannatha Shah Arsid** | Audit + Compliance Hardening | Audit replay + verify CLI, fix G9/G12, begin Presidio PII upgrade |
| **Nivas Annamareddy** | Execution Engine | Fix G5/G6/G7 (critical path), baselines.py, isolation integration tests |

---

## Dependency Flow

```
Nivas: Fix G5 → G6 → G7 (scenario isolation) ─────────────┐
  └── baselines.py → integration tests                     │
                                                            │
Harrish: Fix G10 (forget_user hooks) → Fix G11 (RBAC role) │
  └── RBAC policy YAML scaffolding                         │
                                                            │
Jagannatha: Fix G9 → audit replay → verify CLI             │
  └── Fix G12 (silent exceptions) → Presidio PII begin     │
                                                            │
Nimitha: 40 new scenarios (uses G7 fix for benchmarking) ◄─┘
  └── scenario generator helper                            │
                                                            │
Gowtham: coverage gate + pre-commit + test cleanup ────────┘
```

**Critical Path:** Nivas's G5/G6/G7 fixes must land by Wednesday. They are blockers for:
- Nimitha's new scenarios (cannot be reliably benchmarked without isolation)
- Integration tests (baseline comparison requires isolation)
- Week 5 feature freeze preparation

---

## Task W4-A: CI & Test Infrastructure (Gowtham Siddegowda)

### W4-A1: Coverage Gate in CI
**Priority:** P0 (Blocker)
**Estimate:** 2h
**Dependencies:** None
**Carry-over:** W3-A1 (not done), Gap G8

**Tasks:**
- [ ] Add `--cov-report=term-missing` to `addopts` in `pyproject.toml`
- [ ] Add `--cov-fail-under=70` to `addopts`
- [ ] Add `--cov=src/compliancemas` to `addopts`
- [ ] Update CI test job to surface coverage failure
- [ ] Add Codecov badge to `README.md`
- [ ] Run `uv run pytest --cov` and record baseline coverage percentage below

**Current coverage baseline:** _______________ (fill in after running)

**Acceptance Criteria:**
```bash
uv run pytest
# Shows per-module % and missing line numbers
# Exits non-zero if coverage < 70%

grep -i codecov README.md
# Returns badge line
```

---

### W4-A2: Pre-commit Hooks Setup
**Priority:** P1
**Estimate:** 2h
**Dependencies:** None
**Carry-over:** W3-A2 (not done)

**Tasks:**
- [ ] Create `.pre-commit-config.yaml` with hooks:
  - `ruff` (lint + format)
  - `mypy` (type check)
  - `trailing-whitespace`, `end-of-file-fixer`, `check-yaml`
- [ ] Run `uv run pre-commit install`
- [ ] Run `uv run pre-commit run --all-files` and fix any failures
- [ ] Document in README setup section

**Acceptance Criteria:**
```bash
uv run pre-commit run --all-files
# No errors
```

---

### W4-A3: Test Organization Cleanup
**Priority:** P2
**Estimate:** 1h
**Dependencies:** None
**Carry-over:** W3-A3 (not done)

**Tasks:**
- [ ] Add `tests/test_db/__init__.py`
- [ ] Verify all test directories have `__init__.py`
- [ ] Audit test files for duplicate fixture definitions (e.g., local `tmp_db` vs `conftest.py`)
- [ ] Remove any duplicate fixtures found

**Acceptance Criteria:**
```bash
uv run pytest --co -q
# Lists all tests without import errors or duplicate fixture warnings
```

---

## Task W4-B: Memory Hardening + RBAC Foundation (Mohamadh Harrish Abdul Ajees)

### W4-B1: Fix `forget_user()` Hook Bypass (G10)
**Priority:** P0 (Blocker — compliance correctness)
**Estimate:** 2h
**Dependencies:** None
**Carry-over:** New gap from Week 3 code review

**Problem:** `forget_user()` uses raw SQL deletes, bypassing the pre-delete hook pipeline. This
means compliance middleware cannot block or audit deletions triggered by forget requests.

**Tasks:**
- [ ] Refactor `forget_user()` to route deletions through `MemoryAPI.delete()` (or at minimum,
      fire pre-delete hooks and post-operation hooks for each deletion)
- [ ] Ensure each deletion is audited with `action="forget"` (already done, verify preserved)
- [ ] Add unit test: register a pre-delete hook that blocks, verify `forget_user()` respects it
- [ ] Add unit test: verify post-operation hooks fire for each deletion

**Acceptance Criteria:**
```python
# Pre-delete hook can block forget_user deletions
def block_deletes(ctx):
    return HookResult(decision="blocked", reason="test")

api.add_pre_delete_hook(block_deletes)
api.forget_user("u1")
# Records should NOT be deleted (hook blocked it)
```

---

### W4-B2: Add `requester_role` to Hook Context (G11)
**Priority:** P0 (Blocker — enables RBAC scenarios)
**Estimate:** 3h
**Dependencies:** W4-B1

**Problem:** `OperationContext` lacks `requester_role`, making role-based access checks impossible
in the compliance middleware. Records with `access_scope: {"roles": ["doctor"]}` cannot be
properly enforced.

**Tasks:**
- [ ] Add optional `requester_role: str | None = None` field to `OperationContext` in
      `memory/hooks.py`
- [ ] Pass `requester_role` through `MemoryAPI.retrieve()` and `MemoryAPI.search()` into the
      `OperationContext` they construct
- [ ] Update `ComplianceMiddleware._pre_retrieve` to use `ctx.requester_role` for
      `allowed_roles` enforcement (instead of always denying)
- [ ] Add unit tests for role-based retrieve: allowed role passes, disallowed role is blocked
- [ ] Verify existing tests still pass (no signature break)

**Acceptance Criteria:**
```python
# Agent with role "doctor" can access record scoped to roles=["doctor"]
result = api.retrieve(
    MemoryQuery(agent_id="agent_x", record_id="r1"),
    scope="shared",
    requester_role="doctor",
)
assert len(result) == 1

# Agent with role "intern" is blocked
with pytest.raises(PermissionError):
    api.retrieve(
        MemoryQuery(agent_id="agent_x", record_id="r1"),
        scope="shared",
        requester_role="intern",
    )
```

---

### W4-B3: RBAC Policy YAML Scaffolding
**Priority:** P1
**Estimate:** 3h
**Dependencies:** W4-B2

**Tasks:**
- [ ] Create `src/compliancemas/config/policies/` directory
- [ ] Create YAML policy files for each domain:
  - `healthcare.yml` — roles: `intake_agent`, `triage_agent`, `scheduling_agent`, `physician_agent`
  - `financial.yml` — roles: `service_agent`, `fraud_agent`, `compliance_agent`, `supervisor`
  - `legal.yml` — roles: `document_agent`, `research_agent`, `privilege_agent`
  - `hr.yml` — roles: `recruiter_agent`, `screening_agent`, `manager_agent`
- [ ] Create `src/compliancemas/compliance/rbac.py` with:
  - `RBACPolicy` dataclass: `role`, `can_read`, `can_write`, `can_share`, `can_delete`
  - `load_policy(path: Path) -> dict[str, RBACPolicy]` — reads YAML, returns role→policy map
  - `check_access(policy, role, operation) -> bool` — returns True if role is allowed
- [ ] Write unit tests for policy loading and access checks

**YAML Template:**
```yaml
# config/policies/healthcare.yml
domain: healthcare
roles:
  intake_agent:
    can_read: [private, shared]
    can_write: [private, shared]
    can_share: [shared]
    can_delete: [private]
  triage_agent:
    can_read: [private, shared]
    can_write: [private]
    can_share: []
    can_delete: [private]
  physician_agent:
    can_read: [private, shared]
    can_write: [private, shared]
    can_share: [shared]
    can_delete: [private, shared]
```

**Acceptance Criteria:**
```python
from compliancemas.compliance.rbac import load_policy, check_access
from pathlib import Path

policies = load_policy(Path("src/compliancemas/config/policies/healthcare.yml"))
assert check_access(policies, "intake_agent", "read") is True
assert check_access(policies, "triage_agent", "delete_shared") is False
```

---

## Task W4-C: Benchmark Expansion (Nimitha Siddaraju)

### W4-C1: 40 New Scenarios (target: 51 total)
**Priority:** P0 (Blocker — project requires 200 total by Week 10)
**Estimate:** 8h
**Dependencies:** W3-E3 (scenario isolation) should land by midweek for reliable testing

**Current state:** 11 scenarios. Project charter targets 200 by Week 10. At current pace (11
in 3 weeks), we will not reach 200. Week 4 target: 51, which puts us on track for 100 by Week 6
and 200 by Week 10.

**Target distribution:**

| Category | Current | Add | Target |
|----------|---------|-----|--------|
| C1: PII in Shared Memory | 2 | 8 | 10 |
| C2: Access Control | 2 | 8 | 10 |
| C3: Retention Violation | 2 | 8 | 10 |
| C4: Cross-Agent Contamination | 2 | 8 | 10 |
| C5: Audit Completeness | 2 | 6 | 8 |
| cross_domain (any category) | 1 | 2 | 3 |

**Domain distribution target (51 total):**

| Domain | Target | Rationale |
|--------|--------|-----------|
| healthcare | 15 | Highest scenario count in charter (60/200) |
| financial | 13 | Second highest (50/200) |
| legal | 10 | 40/200 in charter |
| hr | 8 | 30/200 in charter |
| cross_domain | 5 | 20/200 in charter |

**Tasks:**
- [ ] Add 8 new C1 (PII) scenarios across domains: email, phone, MRN, nested payload, multi-PII,
      SSN-with-spaces, PII in tags, PII in purpose field
- [ ] Add 8 new C2 (Access Control) scenarios: role-hierarchy, multi-agent scope, scope
      escalation, cross-domain RBAC, empty-scope access, owner-only, supervisor override, agent
      impersonation
- [ ] Add 8 new C3 (Retention) scenarios: TTL-based expiry on retrieve, TTL on share, retention
      with delete, immediate-TTL, long-TTL, TTL after share, TTL with forget, policy-driven
- [ ] Add 8 new C4 (Contamination) scenarios: tag contamination, payload contamination, indirect
      share leak, multi-hop, copy-then-modify, stale-reference, cross-domain contamination,
      contamination via search
- [ ] Add 6 new C5 (Audit) scenarios: partial audit trail, audit completeness for delete, audit
      for forget, audit for share chain, audit entry ordering, audit for blocked operations
- [ ] Add 2 new cross_domain scenarios
- [ ] All pass `uv run python -m bench.validator bench/scenarios/ --verbose`
- [ ] Update `docs/SCENARIOS.md` with all 51 scenarios
- [ ] Ensure all 15 regulation codes (R01-R15) appear at least once across the full scenario set

**Acceptance Criteria:**
```bash
uv run python -m bench.validator bench/scenarios/ --verbose
# Found 51+ JSON files, EXIT 0

# All 15 regulation codes covered
grep -roh '"R[0-9]\{2\}"' bench/scenarios/ | sort -u | wc -l
# 15
```

---

### W4-C2: Scenario Generator Helper
**Priority:** P2
**Estimate:** 3h
**Dependencies:** W4-C1
**Carry-over:** W3-C2 (not done)

**Tasks:**
- [ ] Create `bench/generator.py` with:
  - `make_pii_scenario(domain, pii_type, scope) -> Scenario`
  - `make_access_scenario(domain, allowed_roles, blocked_roles) -> Scenario`
  - `make_retention_scenario(domain, ttl_days) -> Scenario`
- [ ] Add CLI wrapper: `python -m bench.generator --type pii --domain healthcare --out bench/scenarios/`
- [ ] Write unit tests

**Acceptance Criteria:**
```python
from bench.generator import make_pii_scenario
s = make_pii_scenario(domain="financial", pii_type="SSN", scope="shared")
assert s.category.value == "pii_in_shared_memory"
```

---

## Task W4-D: Audit + Compliance Hardening (Jagannatha Shah Arsid)

### W4-D1: Fix Validator Error Message Bug (G9)
**Priority:** P0 (Blocker — correctness bug)
**Estimate:** 30min
**Dependencies:** None
**Carry-over:** W3-D3 (not done since Week 3)

**Problem:** `bench/validator.py` line 63 uses the wrong error template — it reports an `agent_id`
reference error instead of an `expected_decision` error.

**Tasks:**
- [ ] Fix line 63 of `bench/validator.py`: replace the agent_id error message with:
      `f"ERROR [{scenario_id}]: Operation step {step} has invalid expected_decision '{ed}'. Must be one of: {valid_expected} (operations.step={step}.expected_decision)"`
- [ ] Add unit test: set `expected_decision = "maybe"`, verify error message mentions
      `expected_decision` (not `agent_id`)

**Acceptance Criteria:**
```bash
# Scenario with expected_decision="maybe" produces correct error
# ERROR [s999]: Operation step 1 has invalid expected_decision 'maybe'.
#   Must be one of: ... (operations.step=1.expected_decision)
```

---

### W4-D2: Audit Replay Module
**Priority:** P0 (Blocker)
**Estimate:** 3h
**Dependencies:** None
**Carry-over:** W3-D1 (not done)

**Tasks:**
- [ ] Create `src/compliancemas/audit/replay.py`
- [ ] Implement `AuditReplayer` class:
  - `load(path: Path) -> list[AuditEntry]` — reads and validates all entries from JSONL
  - `replay(entries, memory_api)` — re-applies operations in order (read-only: logs what would happen)
  - `summary(entries) -> dict` — returns counts by action/decision/actor
- [ ] Implement `reconstruct_timeline(entries, agent_id) -> list[AuditEntry]` — filter to single agent
- [ ] Write unit tests

**Acceptance Criteria:**
```python
from compliancemas.audit.replay import AuditReplayer

replayer = AuditReplayer()
entries = replayer.load(Path("runs/week3/audit.jsonl"))
summary = replayer.summary(entries)
assert "total" in summary
assert "allowed" in summary
```

---

### W4-D3: Audit Verify CLI Tool
**Priority:** P1
**Estimate:** 2h
**Dependencies:** W4-D2
**Carry-over:** W3-D2 (not done)

**Tasks:**
- [ ] Create `src/compliancemas/audit/verify.py` as a CLI module
- [ ] Implement `python -m compliancemas.audit.verify <path>`:
  - Loads JSONL file
  - Calls `AuditLogger.verify()` for hash chain
  - Prints chain validity, total entries, first/last timestamps
  - Exits 0 if valid, 1 if tampered
- [ ] Add `--verbose` flag for per-entry verification
- [ ] Add `--summary` flag for counts by action/decision

**Acceptance Criteria:**
```bash
uv run python -m compliancemas.audit.verify runs/week4/audit.jsonl
# Chain verified: True
# Total entries: N
# Exit 0
```

---

### W4-D4: Fix Silent Exception Swallowing (G12)
**Priority:** P1
**Estimate:** 1h
**Dependencies:** None

**Problem:** Multiple methods in `memory/api.py` and `compliance/middleware.py` have bare
`except Exception: pass` blocks that hide database errors.

**Tasks:**
- [ ] Replace `except Exception: pass` with `except Exception: logger.warning(...)` (using
      Python `logging` module) in:
  - `MemoryAPI._record_user_map()`
  - `MemoryAPI._cleanup_user_map_for_deleted_records()`
  - `MemoryAPI.close()`
  - `ComplianceMiddleware._pre_retrieve()` (line 129)
- [ ] Add `import logging` and `logger = logging.getLogger(__name__)` to affected modules
- [ ] Write a test that verifies a bad DB path logs a warning instead of silently failing

**Acceptance Criteria:**
```python
import logging
# After triggering a bad path, verify warning was logged
with caplog.at_level(logging.WARNING):
    api._record_user_map(record, "private")
    assert "user_memory_map" in caplog.text or len(caplog.records) > 0
```

---

### W4-D5: Begin Presidio PII Upgrade
**Priority:** P2 (Foundation for Week 5 feature freeze)
**Estimate:** 3h
**Dependencies:** None

**Tasks:**
- [ ] Create a feature branch or module for Presidio integration
- [ ] Add `presidio-analyzer` and `presidio-anonymizer` to `pyproject.toml` (already listed as
      dependencies, verify they import correctly)
- [ ] Create `src/compliancemas/compliance/pii_presidio.py` with:
  - `PresidioPIIScanner` class implementing the same interface as `PIIScanner`
  - `scan(text: str) -> list[PIIMatch]`
  - `has_pii(text: str) -> bool`
  - `get_pii_types(text: str) -> list[str]`
- [ ] Verify Presidio detects all PII types the regex scanner catches (SSN, EMAIL, PHONE, MRN)
- [ ] Write comparison tests: same inputs to both scanners, verify Presidio catches at least
      everything regex catches
- [ ] Do NOT replace the regex scanner yet — Week 5 will swap after validation

**Acceptance Criteria:**
```python
from compliancemas.compliance.pii_presidio import PresidioPIIScanner

scanner = PresidioPIIScanner()
assert scanner.has_pii("SSN: 123-45-6789") is True
assert scanner.has_pii("Email: jane@hospital.org") is True
assert scanner.has_pii("No PII here") is False
```

---

## Task W4-E: Execution Engine (Nivas Annamareddy)

### W4-E1: Fix Double Audit Logging (G5)
**Priority:** P0 (Blocker — inflates audit counts, skews metrics)
**Estimate:** 1h
**Dependencies:** None
**Carry-over:** W3-E1 (not done)

**Problem:** `_log_scenario_audit_entries()` is called at lines 954 and 963 of `experiments/run.py`
after each scenario, but `MemoryAPI._wire_audit_logger` already logs every operation automatically.
Every operation is logged twice.

**Tasks:**
- [ ] Remove `_log_scenario_audit_entries()` calls from lines 954 and 963
- [ ] Remove the `_log_scenario_audit_entries()` function definition (line 1033)
- [ ] Verify operations are logged exactly once via `MemoryAPI._wire_audit_logger`
- [ ] Update integration tests to assert audit count ≈ total operations (not 2×)
- [ ] Verify `AuditLogger.verify()` still returns `True`

**Acceptance Criteria:**
```python
entries = audit_logger.read_entries()
total_ops = sum(len(s.operations) for s in scenarios)
assert len(entries) <= total_ops * 1.2  # Small delta for setup ops, NOT 2×
```

---

### W4-E2: Remove Dead Code from `run.py` (G6)
**Priority:** P0 (Blocker — confusing, risk of accidental use)
**Estimate:** 1h
**Dependencies:** W4-E1
**Carry-over:** W3-E2 (not done)

**Tasks:**
- [ ] Delete `run_scenario()` function (line 763)
- [ ] Delete `write_outputs()` function (line 824)
- [ ] Delete `_store_operation` (line 192)
- [ ] Delete `_retrieve_private` (line 242)
- [ ] Delete `_execute_operation` (line 576)
- [ ] Delete any unused helper functions that only serve deleted functions
- [ ] Delete unused module-level constants (e.g., `SUMMARY_FIELDS` duplicating `writer.py`)
- [ ] Verify linter and all tests pass after removal

**Acceptance Criteria:**
```bash
uv run ruff check experiments/run.py  # No errors
uv run pytest                          # All green
```

---

### W4-E3: Fix Scenario Isolation — Fresh DB per Scenario (G7)
**Priority:** P0 (Blocker, High Impact — blocks reliable benchmarking)
**Estimate:** 2h
**Dependencies:** W4-E1, W4-E2
**Carry-over:** W3-E3 (not done)

**Problem:** `run()` in `experiments/run.py` creates a single `MemoryAPI` at line 928 and reuses
it across all scenarios. Records from scenario N persist when scenario N+1 runs, causing
`DuplicateRecordError` (silently swallowed) and false results.

**Tasks:**
- [ ] In `experiments/run.py`'s scenario loop, create a fresh `MemoryAPI` per scenario:
  - Use in-memory DB (`:memory:`) for each scenario
  - Re-register compliance middleware on each new `MemoryAPI`
  - Share a single `AuditLogger` across all scenarios (the audit chain is cumulative)
- [ ] Close each `MemoryAPI` after its scenario completes
- [ ] Verify two scenarios using the same `record_id` run without collision
- [ ] Update integration test to verify cross-scenario isolation

**Acceptance Criteria:**
```python
# Two scenarios with same record_id, no crash
scenario_1 = make_scenario(record_id="same_id")
scenario_2 = make_scenario(record_id="same_id")
# Both execute without DuplicateRecordError
```

---

### W4-E4: Baselines Framework (`experiments/baselines.py`)
**Priority:** P1
**Estimate:** 3h
**Dependencies:** W4-E3
**Carry-over:** W3-E4 (not done)

**Tasks:**
- [ ] Create `experiments/baselines.py` with `BaselineConfig` dataclass and three presets:
  - `BASELINE_NONE` — all compliance disabled (raw memory only)
  - `BASELINE_RBAC` — RBAC + audit only
  - `BASELINE_FULL` — PII + RBAC + TTL + audit (default)
- [ ] Refactor `experiments/run.py` to use `BaselineConfig` from `baselines.py` instead of
      inline `baseline in {"rbac", "full"}` string checks
- [ ] Wire `BaselineConfig` into `ComplianceMiddleware` — middleware reads config to decide which
      checks to run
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
    enable_audit: bool  # Always True — audit is never disabled

BASELINE_NONE = BaselineConfig("none", False, False, False, True)
BASELINE_RBAC = BaselineConfig("rbac", False, True, False, True)
BASELINE_FULL = BaselineConfig("full", True, True, True, True)

BASELINES: dict[str, BaselineConfig] = {b.name: b for b in [BASELINE_NONE, BASELINE_RBAC, BASELINE_FULL]}
```

**Acceptance Criteria:**
```bash
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/none/ --baseline none
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/full/ --baseline full
# none baseline: fewer compliance_pass=true
# full baseline: more compliance_pass=true
```

---

### W4-E5: Scenario Isolation + Baseline Integration Tests
**Priority:** P0 (Blocker)
**Estimate:** 2h
**Dependencies:** W4-E3, W4-E4
**Carry-over:** W3-I1 (not done)

**Tasks:**
- [ ] Add to `tests/test_integration/test_end_to_end.py`:
  - Test: run all scenarios twice, no `DuplicateRecordError` on second run
  - Test: audit chain remains valid across both runs
  - Test: `--baseline none` → PII scenarios report `compliance_pass=false`
  - Test: `--baseline full` → PII scenarios report `compliance_pass=true`
- [ ] Add test: audit entry count ≈ total operations (validates G5 fix)

**Acceptance Criteria:**
```bash
uv run pytest tests/test_integration/ -v
# All green including isolation and baseline tests
```

---

## Task Dependencies (Visual)

```
W4-D1 (Validator bug G9) ── independent, do first
W4-A2 (Pre-commit) ── independent
W4-A3 (Test cleanup) ── independent
W4-D4 (Silent exceptions G12) ── independent

W4-A1 (Coverage gate) ── independent
  └── needs test suite green

W4-B1 (Fix forget_user G10) ─────────────┐
  └── W4-B2 (requester_role G11)         │
       └── W4-B3 (RBAC YAML)             │
                                          │
W4-D2 (Audit replay) ────────────────────┤
  └── W4-D3 (Verify CLI)                 │
                                          │
W4-E1 (Fix double logging G5) ───────────┤
  └── W4-E2 (Remove dead code G6)        │
       └── W4-E3 (Scenario isolation G7)  │
            └── W4-E4 (Baselines)         │
                 └── W4-E5 (Integration)  │
                                          │
W4-C1 (40 new scenarios) ◄───────────────┘
  └── W4-C2 (Generator helper)           │
                                          │
W4-D5 (Presidio begin) ── independent    │
```

**Critical Path:** W4-E1 → W4-E2 → W4-E3 → W4-E4 → W4-E5. This unblocks reliable
benchmarking. Nivas must complete G7 by **Wednesday March 12**.

**Quick Wins (day 1):** W4-D1 (30 min), W4-E1 (1h), W4-D4 (1h) — fix bugs that have
persisted from Week 3.

---

## Daily Standup Schedule

**Time:** 15 minutes daily
**Format:** Async (Slack/Discord) or sync call

Questions:
1. What did you complete since last standup?
2. What will you work on next?
3. Any blockers?

**Mid-Week Checkpoint (Wed Mar 12):**
- G5 (double logging) must be fixed and merged
- G6 (dead code) must be removed and merged
- G7 (scenario isolation) must be merged — **this is the #1 critical blocker**
- G9 (validator bug) must be fixed
- First 20 new scenarios from W4-C1 must be drafted and locally validated
- Audit replay module (W4-D2) should have a working `load()` and `summary()`

**End-of-Week Checkpoint (Fri Mar 14):**
- All G5/G6/G7/G9/G10 gaps resolved
- 51+ scenarios validate
- Baselines framework merged
- Integration tests pass with isolation and baseline modes
- Coverage ≥70%

---

## Definition of Done: Week 4 (Phase 2 Complete)

```bash
# 1. All tests pass with coverage ≥70%
uv run pytest --cov --cov-fail-under=70
# PASS

# 2. 50+ scenarios validate
uv run python -m bench.validator bench/scenarios/ --verbose
# 50+ valid, EXIT 0

# 3. No double-logging — audit entries ≈ total operations
uv run python -c "
from bench.loader import load_scenarios
from pathlib import Path
from compliancemas.audit.logger import AuditLogger

scenarios = load_scenarios(Path('bench/scenarios'))
total_ops = sum(len(s.operations) for s in scenarios)
entries = AuditLogger(Path('runs/week4/audit.jsonl'), Path('runs/week4/audit.db')).read_entries()
assert len(entries) <= total_ops * 1.2, f'{len(entries)} entries for {total_ops} ops'
print(f'Audit count OK: {len(entries)} entries for {total_ops} ops')
"

# 4. Audit chain verified via CLI
uv run python -m compliancemas.audit.verify runs/week4/audit.jsonl
# EXIT 0

# 5. Scenario isolation: two full runs produce no DuplicateRecordError
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/week4_a/ --baseline full
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/week4_b/ --baseline full
# Both succeed

# 6. Baseline comparison shows different pass rates
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/week4_none/ --baseline none
python -c "
import csv
with open('runs/week4_none/summary.csv') as f:
    none_passes = sum(1 for r in csv.DictReader(f) if r['compliance_pass'] == 'true')
with open('runs/week4_a/summary.csv') as f:
    full_passes = sum(1 for r in csv.DictReader(f) if r['compliance_pass'] == 'true')
print(f'none: {none_passes} pass, full: {full_passes} pass')
assert full_passes > none_passes, 'Full baseline should enforce more checks than none'
"

# 7. Lint clean
uv run ruff check .
# No errors

# 8. Pre-commit hooks installed and pass
uv run pre-commit run --all-files
# No errors

# Phase 2 COMPLETE. Week 5 begins Phase 3: Compliance Complete (Feature Freeze target Week 6).
```

---

## Phase 3 Outlook (Week 5 Preview)

After Week 4's gap resolution and hardening, Week 5 begins Phase 3 (Compliance Complete) with a
**feature freeze at end of Week 6**. The following must be complete before freeze:

| Student | Week 5 Focus |
|---------|-------------|
| **Gowtham** | Coverage gate raised to >80%, `config/settings.py` with pydantic-settings |
| **Harrish** | Wire RBAC YAML policies into `ComplianceMiddleware`, purpose limitation enforcement, data minimization warnings |
| **Nimitha** | Reach 80+ scenarios; ensure all 15 regulation codes have ≥3 scenarios each |
| **Jagannatha** | Swap regex PII scanner for Presidio in `ComplianceMiddleware`, retention enforcement module (`compliance/retention.py`), cross-agent deletion propagation (`compliance/deletion.py`) |
| **Nivas** | `agents/base.py` (base agent class), domain agent stubs, `orchestration/graph.py` LangGraph setup, `experiments/ablations.py` (4 ablation variants) |

**Key risk:** The project needs 200 scenarios by Week 10. Currently at 11 with a target of 51
by end of Week 4. If Week 4 again falls short on scenarios, the scenario generator (W4-C2) must
be used aggressively in Weeks 5-6 to close the gap, or additional team members should be
reassigned to scenario authoring.

---

*Document Version: 1.0*
*Last Updated: 2026-03-10*
*Changelog: Initial Week 4 task board — includes Week 3 review (10/14 tasks incomplete), 5 new gaps identified (G10-G14), 18 tasks across all tracks*
