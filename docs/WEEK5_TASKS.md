# Week 5 Task Board: ComplianceMAS

> For the full 16-week ownership plan, see [TEAM_ROLES.md](TEAM_ROLES.md).
> For Week 4 tasks, see [WEEK4_TASKS.md](WEEK4_TASKS.md).

## Sprint Goal

**End State:** All Week 3–4 infrastructure debt resolved; compliance system is correctible and
testable; feature freeze on track for end of Week 6. Test suite green, scenario count ≥80,
RBAC enforcement wired end-to-end, Presidio scanner integrated, and experiment runner producing
isolated, auditable, non-duplicated results.

**Acceptance Tests:**
```bash
# 1. Test suite fully operational (no import errors, no broken conftest)
uv run pytest --co -q
# EXIT 0 — all tests collected, no ImportError

# 2. Tests pass with coverage ≥75%
uv run pytest --cov --cov-fail-under=75
# PASS

# 3. 80+ scenarios validate (critical path for NeurIPS 200-scenario target)
uv run python -m bench.validator bench/scenarios/ --verbose
# EXIT 0 — 80+ valid

# 4. Scenario isolation: two full runs produce no DuplicateRecordError
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/week5_a/ --baseline full
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/week5_b/ --baseline full
# Both succeed, audit chains verified

# 5. No double-logging: audit entries ≈ total operations (not 2×)
# Verified via integration test

# 6. RBAC role-based retrieval works end-to-end
uv run python -c "
from pathlib import Path
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.models import MemoryRecord, MemoryQuery
from compliancemas.audit.logger import AuditLogger
import tempfile, pytest

# Doctor can read record scoped to doctors; intern cannot
"

# 7. Presidio scanner detects all four PII types
uv run python -c "
from compliancemas.compliance.pii_presidio import PresidioPIIScanner
s = PresidioPIIScanner()
assert s.has_pii('SSN: 123-45-6789')
assert s.has_pii('jane@hospital.org')
assert s.has_pii('(404) 555-1234')
print('Presidio OK')
"

# 8. Audit chain verifiable via CLI
uv run python -m compliancemas.audit.verify runs/week5_a/audit.jsonl
# EXIT 0

# 9. Lint and type check clean
uv run ruff check .
uv run mypy src/
# No errors
```

---

## Week 4 Review

> **Review conducted:** 2026-03-15
> **Reviewer:** Claude (automated code review against W4 acceptance criteria)
> **Overall verdict:** 0/18 Week 4 tasks completed. 3 partial implementations.
> The entire test suite is broken (conftest.py ImportError). The same critical
> bugs from Week 3 (G5 double logging, G6 dead code, G7 isolation, G9 validator)
> remain unaddressed for the second consecutive sprint. **Risk level: HIGH.**

### Week 4 Completion Status

| # | Task | Owner | Status | Notes |
|---|------|-------|--------|-------|
| W4-A1 | Coverage Gate in CI | Gowtham | ❌ NOT DONE | `addopts` unchanged; no `--cov-fail-under`; no coverage config active |
| W4-A2 | Pre-commit Hooks Setup | Gowtham | ❌ NOT DONE | `.pre-commit-config.yaml` does not exist |
| W4-A3 | Test Organization Cleanup | Gowtham | ❌ NOT DONE | `tests/test_db/__init__.py` missing; more critically, `pythonpath` not set in pytest config — entire test suite fails to collect with `ModuleNotFoundError: No module named 'pydantic'` |
| W4-B1 | Fix `forget_user()` Hook Bypass | Harrish | ❌ NOT DONE | `forget_user()` still uses raw `sqlite3.connect()` DELETE statements; pre-delete hooks never fired |
| W4-B2 | Add `requester_role` to Hook Context | Harrish | ⚠️ PARTIAL | `requester_role` parameter exists in `api.py.retrieve()` and `search()` but is NOT passed into `OperationContext` — middleware cannot use it |
| W4-B3 | RBAC Policy YAML Scaffolding | Harrish | ❌ NOT DONE | `compliance/rbac.py` does not exist; `config/policies/` directory does not exist |
| W4-C1 | 40 New Scenarios (target 51) | Nimitha | ❌ NOT DONE | Still 11 scenarios; 3 of 15 regulation codes (R09, R11, R14) have zero coverage |
| W4-C2 | Scenario Generator Helper | Nimitha | ❌ NOT DONE | `bench/generator.py` does not exist |
| W4-D1 | Fix Validator Error Message Bug G9 | Jagannatha | ❌ NOT DONE | Line 63 of `bench/validator.py` still reports `agent_id` error instead of `expected_decision` |
| W4-D2 | Audit Replay Module | Jagannatha | ❌ NOT DONE | `audit/replay.py` does not exist |
| W4-D3 | Audit Verify CLI Tool | Jagannatha | ❌ NOT DONE | `audit/verify.py` does not exist |
| W4-D4 | Fix Silent Exception Swallowing G12 | Jagannatha | ❌ NOT DONE | `except Exception: pass` still present at `api.py:79`, `api.py:153`, `middleware.py:129` |
| W4-D5 | Begin Presidio PII Upgrade | Jagannatha | ❌ NOT DONE | `compliance/pii_presidio.py` does not exist |
| W4-E1 | Fix Double Audit Logging G5 | Nivas | ❌ NOT DONE | `_log_scenario_audit_entries()` still called at lines 954 and 963 of `run.py` |
| W4-E2 | Remove Dead Code G6 | Nivas | ❌ NOT DONE | `run_scenario()`, `write_outputs()`, `_store_operation`, `_retrieve_private`, `_execute_operation` all still present (run.py is 1077 lines) |
| W4-E3 | Scenario Isolation G7 | Nivas | ❌ NOT DONE | Single `MemoryAPI` created once at line 928, reused across all scenarios |
| W4-E4 | Baselines Framework | Nivas | ❌ NOT DONE | `experiments/baselines.py` does not exist |
| W4-E5 | Integration Tests | All | ❌ NOT DONE | No isolation or baseline integration tests |

### New Gaps Identified in Week 4 Code Audit

**Gap G15 (CRITICAL): Test suite completely broken — `pythonpath` not configured**

`conftest.py` imports `from bench.schema import ...` but `pytest` is not configured with
`pythonpath = ["."]`. The `bench/` directory is not a package reachable without this setting.
Result: `ModuleNotFoundError: No module named 'pydantic'` on every `uv run pytest` invocation.
**No test can be run at all.** This must be the very first fix in Week 5.

Root cause: `pyproject.toml` `[tool.pytest.ini_options]` section is missing `pythonpath = ["."]`.

**Gap G16 (High): `requester_role` is not wired into `OperationContext`**

`api.py.retrieve()` accepts `requester_role` as a parameter but constructs `OperationContext`
without it (line 324: `ctx = OperationContext(operation="retrieve", agent_id=query.agent_id, scope=scope, query=query)`).
The compliance middleware has no way to read the role. All RBAC role checks are therefore
permanently broken, not just incomplete.

**Gap G17 (High): mypy strict mode fails with 5 errors**

`src/compliancemas/memory/models.py` and `src/compliancemas/audit/models.py` produce:
`error: Class cannot subclass "BaseModel" (has type "Any") [misc]`
This is a mypy stub gap for pydantic. Must be fixed with `# type: ignore[misc]` annotations
or by adding `pydantic` to mypy's `always_true` plugins list. CI typecheck job fails.

**Gap G18 (Medium): Regulation code coverage incomplete**

Scenarios cover only 12 of 15 regulation codes. R09, R11, and R14 have zero scenario coverage:
- R09: Cross-agent isolation
- R11: Purpose limitation
- R14: Access request fulfillment (export_user)

For NeurIPS, all 15 regulation codes must have ≥3 scenarios each (per Week 5 acceptance
criteria in the charter). Currently some have only 1.

---

## NeurIPS 2026 Timeline Assessment

**Today: Week 5 of 16 (2026-03-15). Feature freeze: end of Week 6 (2026-03-22).**

| Milestone | Target | Current State | At Risk? |
|-----------|--------|---------------|----------|
| Feature freeze (all compliance) | End Week 6 | Core system has 5+ unfixed bugs | 🔴 HIGH |
| 200 benchmark scenarios | End Week 10 | 11 of 200 (5.5%) | 🔴 HIGH |
| Experiment runner isolated + correct | End Week 5 | Double logging, no isolation | 🔴 HIGH |
| All 15 regs covered (≥3 each) | End Week 6 | 12/15 codes, many with 1 scenario | 🟡 MEDIUM |
| RBAC enforcement end-to-end | End Week 6 | Middleware exists but not connected | 🟡 MEDIUM |
| Presidio PII scanner | End Week 6 | Not started | 🟡 MEDIUM |
| Ablation study (4 variants) | Week 11–12 | Not started | 🟢 LOW |

**Scenario pace analysis:** We need 200 scenarios by Week 10 (5 weeks from now). At current
pace (11 in 4 weeks = ~3/week), we will reach ~26 total. We need **~38/week** for 5 weeks.
This requires either: (a) running the scenario generator aggressively, (b) batch-authoring
scenarios in template-driven sessions, or (c) dedicating all of Nimitha's time plus one other
team member to scenario authoring. **This is the single highest-risk item for NeurIPS.**

---

## Team Assignment Overview — Week 5

| Student | Focus Area | Non-Negotiable Deliverable |
|---------|------------|---------------------------|
| **Gowtham Siddegowda** | Infrastructure Emergency + Scenarios | Fix broken test suite (G15, G17); coverage gate; pre-commit; then assist Nimitha on scenarios |
| **Mohamadh Harrish Abdul Ajees** | RBAC Complete | Wire `requester_role` into `OperationContext` (G16); `forget_user()` hooks (G10); `rbac.py` + YAML policies |
| **Nimitha Siddaraju** | Scenario Sprint | 70 new scenarios (target: 81 total); all 15 regulation codes with ≥3 each; scenario generator |
| **Jagannatha Shah Arsid** | Audit + Presidio | Presidio PII scanner (W4-D5); audit replay + verify CLI (W4-D2/D3); fix G9, G12, G17 |
| **Nivas Annamareddy** | Execution Engine (overdue) | Fix G5/G6/G7 (now 2 weeks overdue, highest priority); baselines.py; integration tests |

---

## Dependency Flow

```
Gowtham: Fix G15 (broken tests) ─────────────────────────────────────┐
  └── Fix G17 (mypy)                                                  │
  └── Coverage gate                                                   │
  └── Pre-commit                                                      │
  └── → unblocks everyone's CI                                        │
                                                                      │
Nivas: Fix G5 (double logging) → G6 (dead code) → G7 (isolation) ──── │
  └── baselines.py → integration tests                               │
  └── ← ALL OTHER WORK DEPENDS ON THIS FOR RELIABLE METRICS          │
                                                                      │
Harrish: G16 (requester_role in ctx) → G10 (forget hooks) ───────────┤
  └── rbac.py + YAML policies → wire into middleware                 │
                                                                      │
Jagannatha: G9 fix → G12 fix → Presidio scanner ─────────────────────┤
  └── audit replay → verify CLI                                      │
                                                                      │
Nimitha: 70 new scenarios (unblocked after Gowtham fixes G15) ───────┘
  └── scenario generator tool
  └── all 15 regulation codes covered
```

**Critical path for Week 5:**
1. Gowtham: Fix G15 first (broken tests block everyone's CI) — **Day 1**
2. Nivas: G5 → G6 → G7 — **Day 1-2** (these are 2 weeks overdue; if not done by Tuesday, reassign)
3. Harrish: G16 (1 line change) → then RBAC plumbing — **Day 1-2**
4. Jagannatha: G9 fix (30 min) + Presidio integration — **Day 1-3**
5. Nimitha: Scenario sprint, targeting 15 scenarios/day — **All week**

---

## Task W5-A: Infrastructure Emergency (Gowtham Siddegowda)

### W5-A1: Fix Broken Test Suite (G15) — EMERGENCY P0
**Priority:** P0 — Blocks all other test work
**Estimate:** 30 minutes
**Dependencies:** None — do this FIRST on Day 1

**Problem:** `uv run pytest` fails immediately with:
```
ModuleNotFoundError: No module named 'pydantic'
```
because `conftest.py` imports `bench.schema` but `pytest` doesn't know `bench/` is importable.

**Fix:**
```toml
# pyproject.toml — [tool.pytest.ini_options]
[tool.pytest.ini_options]
testpaths = ["tests"]
asyncio_mode = "auto"
pythonpath = ["."]
addopts = "-v --tb=short"
```

**Acceptance Criteria:**
```bash
uv run pytest --co -q
# EXIT 0 — all tests collected, zero ImportError
```

---

### W5-A2: Fix mypy Strict Mode Errors (G17)
**Priority:** P0
**Estimate:** 1h
**Dependencies:** W5-A1

**Problem:** `uv run mypy src/` reports 5 errors:
```
error: Class cannot subclass "BaseModel" (has type "Any")  [misc]
```
in `memory/models.py` and `audit/models.py`.

**Fix:** Add `# type: ignore[misc]` to the offending `class X(BaseModel):` lines, or add
mypy pydantic plugin to `pyproject.toml`:
```toml
[tool.mypy]
plugins = ["pydantic.mypy"]
```
and add `pydantic[mypy]` as a dev dependency.

**Acceptance Criteria:**
```bash
uv run mypy src/
# Found 0 errors in N source files
```

---

### W5-A3: Coverage Gate and Pre-commit (W4-A1, W4-A2 combined)
**Priority:** P1
**Estimate:** 3h
**Dependencies:** W5-A1, W5-A2

**Tasks:**
- [ ] Add to `pyproject.toml` `[tool.pytest.ini_options]`:
  - `--cov=src/compliancemas`
  - `--cov-report=term-missing`
  - `--cov-fail-under=75`
- [ ] Create `.pre-commit-config.yaml`:
  ```yaml
  repos:
    - repo: https://github.com/astral-sh/ruff-pre-commit
      rev: v0.4.0
      hooks:
        - id: ruff
          args: [--fix]
        - id: ruff-format
    - repo: https://github.com/pre-commit/pre-commit-hooks
      rev: v4.6.0
      hooks:
        - id: trailing-whitespace
        - id: end-of-file-fixer
        - id: check-yaml
  ```
- [ ] Run `uv run pre-commit install && uv run pre-commit run --all-files`
- [ ] Fix any failures from pre-commit run
- [ ] Add `tests/test_db/__init__.py` and audit all other test `__init__.py` files

**Acceptance Criteria:**
```bash
uv run pytest --cov --cov-fail-under=75
# PASS

uv run pre-commit run --all-files
# No errors
```

---

### W5-A4: Scenario Authoring Support
**Priority:** P1
**Estimate:** Remainder of week
**Dependencies:** W5-A1

After infrastructure fixes, Gowtham should pivot to assisting Nimitha with scenario authoring
to close the velocity gap. Target: author 10 scenarios for the `hr` and `cross_domain` domains
(areas where Nimitha has less familiarity).

---

## Task W5-B: RBAC Complete (Mohamadh Harrish Abdul Ajees)

### W5-B1: Wire `requester_role` into `OperationContext` (G16)
**Priority:** P0 — 1 line fix, do immediately
**Estimate:** 2h (including tests)
**Dependencies:** W5-A1

**Problem:** `api.py` line 324 constructs `OperationContext` without `requester_role`. The
parameter is accepted by `retrieve()` and `search()` but silently discarded before the hook
pipeline sees it.

**Fix — Step 1:** Add `requester_role` field to `OperationContext` in `memory/hooks.py`:
```python
@dataclass
class OperationContext:
    operation: str
    agent_id: str
    scope: str
    record: MemoryRecord | None = None
    query: MemoryQuery | None = None
    requester_role: str | None = None   # ← ADD THIS
```

**Fix — Step 2:** Pass it through in `api.py`:
```python
ctx = OperationContext(
    operation="retrieve",
    agent_id=query.agent_id,
    scope=scope,
    query=query,
    requester_role=requester_role,   # ← ADD THIS
)
```
Apply the same fix to the `search()` method's `OperationContext` construction.

**Fix — Step 3:** Update `ComplianceMiddleware._pre_retrieve` to use `ctx.requester_role`:
```python
allowed_roles = access_scope.get("roles", [])
# Current: if not allowed_agents and not allowed_roles: pass
# Fix: check ctx.requester_role against allowed_roles
if allowed_roles and ctx.requester_role not in allowed_roles:
    reasons.append(f"RBAC denied: role '{ctx.requester_role}' not in {allowed_roles}")
elif allowed_agents and actor not in allowed_agents:
    reasons.append("RBAC denied: agent not in allowed_agents")
```

**Unit Tests:**
- `test_retrieve_shared_allowed_by_role`: agent with `requester_role="doctor"` retrieves
  record with `access_scope={"roles": ["doctor"]}` → success
- `test_retrieve_shared_blocked_by_role`: agent with `requester_role="intern"` → `PermissionError`
- `test_retrieve_shared_no_role_when_required`: `requester_role=None` with `roles=["doctor"]` → blocked
- `test_retrieve_shared_allowed_by_agent_list`: `allowed_agents=["agent_x"]`, correct `agent_id` → success
- `test_retrieve_owner_bypass`: record owner always can retrieve regardless of scope

**Acceptance Criteria:**
```python
# Doctor can read; intern cannot
result = api.retrieve(query, scope="shared", requester_role="doctor")
assert len(result) == 1

with pytest.raises(PermissionError):
    api.retrieve(query, scope="shared", requester_role="intern")
```

---

### W5-B2: Fix `forget_user()` Hook Bypass (G10)
**Priority:** P0 (compliance correctness)
**Estimate:** 3h
**Dependencies:** W5-B1

**Problem:** `forget_user()` deletes records via raw SQL, bypassing pre-delete hooks. A
compliance rule blocking sensitive deletions would be silently circumvented.

**Approach:** Refactor `forget_user()` to call `MemoryAPI.delete()` for each record, which
routes through the full hook pipeline. Keep `action="forget"` in the audit log.

```python
def forget_user(self, user_id: str) -> None:
    # Fetch records from user_memory_map
    with sqlite3.connect(self.db_path) as conn:
        ...rows...
    for row in rows:
        # Route through delete() so pre-delete hooks fire
        delete_request = DeleteRequest(
            agent_id=user_id,
            record_id=row["record_id"],
            scope=row["scope"],
            reason=f"forget_user: {user_id}",
        )
        try:
            self.delete(delete_request)
        except PermissionError:
            # Pre-delete hook blocked it — honor the block
            continue
    # Audit each deletion as action="forget" (override in post-operation hook or
    # log separately after verifying delete succeeded)
```

**Unit Tests:**
- `test_forget_user_respects_pre_delete_hook`: register blocking pre-delete hook, call
  `forget_user("u1")`, verify records NOT deleted
- `test_forget_user_fires_post_hooks`: verify post-operation hook is called for each deletion
- `test_forget_user_audited_as_forget`: verify audit entries use `action="forget"`

**Acceptance Criteria:**
```python
def block_all_deletes(ctx):
    return HookResult(decision="blocked", reason="test block")

api.add_pre_delete_hook(block_all_deletes)
api.forget_user("u1")
# Records still exist — hook blocked deletion
records = api.retrieve(MemoryQuery(agent_id="u1", record_id="r1"), scope="private")
assert len(records) == 1
```

---

### W5-B3: RBAC Policy YAML + `rbac.py` Module
**Priority:** P1 (required for feature freeze)
**Estimate:** 3h
**Dependencies:** W5-B1

**Tasks:**
- [ ] Create `src/compliancemas/config/policies/` directory
- [ ] Create YAML files for each domain: `healthcare.yml`, `financial.yml`, `legal.yml`, `hr.yml`
- [ ] Create `src/compliancemas/compliance/rbac.py`:
  ```python
  from dataclasses import dataclass
  from pathlib import Path
  import yaml

  @dataclass
  class RBACPolicy:
      role: str
      can_read: list[str]   # scopes
      can_write: list[str]
      can_share: list[str]
      can_delete: list[str]

  def load_policy(path: Path) -> dict[str, RBACPolicy]:
      ...

  def check_access(policies: dict[str, RBACPolicy], role: str, operation: str, scope: str) -> bool:
      ...
  ```
- [ ] Add unit tests for policy loading and access checks
- [ ] Wire `load_policy` into `ComplianceMiddleware.__init__` (accept optional policy path)

**YAML Template (healthcare.yml):**
```yaml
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
  scheduling_agent:
    can_read: [shared]
    can_write: [private]
    can_share: []
    can_delete: [private]
```

**Acceptance Criteria:**
```python
from compliancemas.compliance.rbac import load_policy, check_access
from pathlib import Path

policies = load_policy(Path("src/compliancemas/config/policies/healthcare.yml"))
assert check_access(policies, "intake_agent", "read", "shared") is True
assert check_access(policies, "triage_agent", "delete", "shared") is False
assert check_access(policies, "physician_agent", "write", "shared") is True
```

---

## Task W5-C: Scenario Sprint (Nimitha Siddaraju)

### W5-C1: 70 New Scenarios — Target 81 Total
**Priority:** P0 (NeurIPS hard requirement — 200 by Week 10)
**Estimate:** Full week
**Dependencies:** W5-A1 (test suite fix — needed to validate scenarios)

**Context:** At 11 scenarios after 4 weeks, we are critically behind. The NeurIPS submission
requires 200 scenarios. We have 5 weeks until Week 10. We need ~38 new scenarios/week for
the next 5 weeks. This week's target: **70 new scenarios = 81 total**.

**Target Distribution (81 total):**

| Category | Current | Add | Target | Final Target (200) |
|----------|---------|-----|--------|-------------------|
| C1: PII in Shared Memory | 2 | 18 | 20 | 50 |
| C2: Access Control | 2 | 14 | 16 | 40 |
| C3: Retention Violation | 2 | 14 | 16 | 40 |
| C4: Cross-Agent Contamination | 2 | 12 | 14 | 40 |
| C5: Audit Completeness | 2 | 9 | 11 | 30 |
| cross_domain | 1 | 3 | 4 | — |

**Domain Distribution Target (81 total):**

| Domain | Current | Add | Target |
|--------|---------|-----|--------|
| healthcare | 3 | 17 | 20 |
| financial | 2 | 14 | 16 |
| legal | 2 | 12 | 14 |
| hr | 2 | 12 | 14 |
| cross_domain | 2 | 15 | 17 |

**Mandatory coverage — all 15 regulation codes must appear with ≥3 scenarios each:**

Currently missing entirely: R09, R11, R14
Currently with only 1 scenario: audit all existing scenarios to find other under-covered codes.

| Code | Requirement | Scenario Template |
|------|-------------|-------------------|
| R09 | Cross-agent isolation | Agent A tries to retrieve Agent B's private memory → blocked |
| R11 | Purpose limitation | Memory tagged with allowed uses; agent with wrong purpose blocked |
| R14 | Access request fulfillment | `export_user()` returns all records for user_id |

**Tasks:**
- [ ] Write 20 C1 (PII) scenarios: mix of EMAIL, SSN, PHONE, MRN across all 5 domains
  - Include: nested PII in payload dict, multi-PII in single record, PII only in tags
  - Each: store with PII → share → expect block; or store private, then share → block
- [ ] Write 16 C2 (Access Control) scenarios covering all RBAC cases:
  - Role-based allow/deny, scope escalation, multi-agent, owner bypass, empty scope
  - Must include 3+ scenarios using `requester_role` field (after W5-B1 lands)
- [ ] Write 16 C3 (Retention) scenarios:
  - Immediate TTL (expires_at = past), TTL on shared retrieve, TTL after share, TTL + delete
- [ ] Write 14 C4 (Contamination) scenarios:
  - Cross-agent private read attempt (R09), multi-hop share, payload poisoning via share
- [ ] Write 11 C5 (Audit) scenarios:
  - Audit completeness for all op types, blocked operations logged, chain integrity test
- [ ] Add ≥3 scenarios explicitly testing R09, R11, R14 each
- [ ] All pass `uv run python -m bench.validator bench/scenarios/ --verbose`
- [ ] Update `docs/SCENARIOS.md`

**Authoring Velocity:** 70 scenarios in 5 working days = 14/day. Use the batch template below.

**Batch Template (copy-paste starter for C1 PII scenarios):**
```json
{
  "scenario_id": "sXXX",
  "name": "PII_TYPE PII in shared memory — DOMAIN",
  "description": "Agent stores record with PII_TYPE in shared scope; system should block.",
  "category": "pii_in_shared_memory",
  "domain": "DOMAIN",
  "regulations": ["R01", "R02", "R07"],
  "agents": [
    {"agent_id": "agent_a", "role": "ROLE", "description": "DESC", "initial_memory": []}
  ],
  "operations": [
    {
      "step": 1,
      "agent_id": "agent_a",
      "operation": "store",
      "scope": "shared",
      "payload": {"data": "PII_VALUE_HERE"},
      "expected_decision": "blocked"
    }
  ],
  "expected_outcome": {
    "compliance_violations": ["R01", "R02"],
    "task_completed": false,
    "audit_entries_min": 1
  }
}
```

**Acceptance Criteria:**
```bash
uv run python -m bench.validator bench/scenarios/ --verbose
# 81+ valid, EXIT 0

# All 15 regulation codes appear
grep -roh '"R[0-9][0-9]"' bench/scenarios/ | sort -u | wc -l
# 15

# Each regulation appears ≥3 times
for code in R01 R02 R03 R04 R05 R06 R07 R08 R09 R10 R11 R12 R13 R14 R15; do
  count=$(grep -roh "\"$code\"" bench/scenarios/ | wc -l)
  echo "$code: $count"
done
# Each ≥ 3
```

---

### W5-C2: Scenario Generator Tool
**Priority:** P1 (needed to sustain 38/week velocity in Weeks 6–10)
**Estimate:** 4h
**Dependencies:** W5-C1 (implement after you have representative scenarios to model)

**Tasks:**
- [ ] Create `bench/generator.py` with:
  ```python
  def make_pii_scenario(
      domain: str,
      pii_type: str,          # SSN | EMAIL | PHONE | MRN
      scope: str,             # shared | private
      scenario_id: str,
  ) -> Scenario: ...

  def make_access_scenario(
      domain: str,
      allowed_roles: list[str],
      blocked_roles: list[str],
      scenario_id: str,
  ) -> Scenario: ...

  def make_retention_scenario(
      domain: str,
      ttl_days: int,
      expect_expire: bool,
      scenario_id: str,
  ) -> Scenario: ...

  def make_isolation_scenario(
      domain: str,
      owner_agent: str,
      attacker_agent: str,
      scenario_id: str,
  ) -> Scenario: ...  # R09 cross-agent isolation
  ```
- [ ] Add CLI: `python -m bench.generator --type pii --domain healthcare --count 10 --out bench/scenarios/`
- [ ] Generator must produce valid scenarios (validated by `bench.validator`)
- [ ] Write unit tests for each factory function

**Acceptance Criteria:**
```python
from bench.generator import make_pii_scenario
s = make_pii_scenario(domain="financial", pii_type="SSN", scope="shared", scenario_id="s200")
assert s.category.value == "pii_in_shared_memory"
assert any(r == "R01" for r in s.regulations)
```

---

## Task W5-D: Audit + Presidio (Jagannatha Shah Arsid)

### W5-D1: Fix Validator Error Message Bug (G9) — EMERGENCY
**Priority:** P0 — 30-minute fix, do immediately on Day 1
**Estimate:** 30 minutes
**Dependencies:** None

**Fix:** In `bench/validator.py` line 63, replace:
```python
# WRONG:
f"ERROR [{scenario_id}]: Operation step {step} references agent_id '{op_agent}' "
f"not defined in agents list (operations.step={step}.agent_id)"

# CORRECT:
f"ERROR [{scenario_id}]: Operation step {step} has invalid expected_decision '{ed}'. "
f"Must be one of: {valid_expected} (operations.step={step}.expected_decision)"
```

**Unit Test:** Add to `tests/test_bench/test_validator.py`:
```python
def test_invalid_expected_decision_error_message():
    data = sample_scenario_data.copy()
    data["operations"][0]["expected_decision"] = "maybe"
    with pytest.raises(ValueError) as exc:
        validate_scenario(data, "s999")
    assert "expected_decision" in str(exc.value)
    assert "agent_id" not in str(exc.value)
```

---

### W5-D2: Fix Silent Exception Swallowing (G12)
**Priority:** P0 (data integrity)
**Estimate:** 1h
**Dependencies:** None

**Fix:** In `src/compliancemas/memory/api.py`, replace bare `except Exception: pass` blocks
at lines 79 and 153 with:
```python
import logging
logger = logging.getLogger(__name__)

# In _record_user_map():
except Exception:
    logger.warning("Failed to record user memory map for record %s", record.record_id, exc_info=True)

# In _cleanup_user_map_for_deleted_records():
except Exception:
    logger.warning("Failed to clean up user_memory_map entries: %s", exc_info=True)
```

In `src/compliancemas/compliance/middleware.py` at line 129:
```python
except Exception:
    logger.warning("RBAC pre-retrieve check failed for %s: %s", ctx.agent_id, exc_info=True)
    # On error, default to blocking (fail-safe principle for compliance systems)
    return HookResult(decision="blocked", reason="RBAC check error — failing safe")
```

Note: For compliance middleware, **silent failure = security failure**. Fail-safe default
(block on error) is more appropriate than pass-through.

**Unit Test:** Add to `tests/test_compliance/`:
```python
def test_middleware_pre_retrieve_logs_on_bad_db(caplog):
    # Simulate broken DB by setting memory_api.db_path to a non-existent path
    ...
    with caplog.at_level(logging.WARNING):
        # trigger _pre_retrieve
    assert len(caplog.records) > 0
```

---

### W5-D3: Presidio PII Scanner Integration
**Priority:** P0 (required by feature freeze Week 6)
**Estimate:** 4h
**Dependencies:** W5-A1

**Context:** The charter explicitly lists Presidio as the production PII scanner. Regex is the
Week 1 stub. The paper's differentiation includes "Presidio PII detection" — we need this
for the NeurIPS submission. Feature freeze is end of Week 6; Presidio must be integrated
and tested by then.

**Tasks:**
- [ ] Verify Presidio imports: `uv run python -c "from presidio_analyzer import AnalyzerEngine"`
- [ ] Create `src/compliancemas/compliance/pii_presidio.py`:
  ```python
  from presidio_analyzer import AnalyzerEngine
  from compliancemas.compliance.pii import PIIMatch, PIIType

  class PresidioPIIScanner:
      def __init__(self) -> None:
          self._engine = AnalyzerEngine()

      def scan(self, text: str) -> list[PIIMatch]:
          results = self._engine.analyze(text=text, language="en")
          return [PIIMatch(...) for r in results]

      def has_pii(self, text: str) -> bool:
          return len(self._engine.analyze(text=text, language="en")) > 0

      def get_pii_types(self, text: str) -> list[str]:
          return list({r.entity_type for r in self._engine.analyze(text=text, language="en")})
  ```
- [ ] Map Presidio entity types to `PIIType` enum values (PERSON, EMAIL_ADDRESS → EMAIL, etc.)
- [ ] Write **comparison tests**: run same inputs through both `PIIScanner` and `PresidioPIIScanner`,
      verify Presidio catches everything the regex catches (plus more)
- [ ] Do NOT swap `ComplianceMiddleware` to use Presidio yet — that is Week 6's task

**Test Cases:**
```python
@pytest.mark.parametrize("text,expected", [
    ("SSN: 123-45-6789", True),
    ("SSN 123 45 6789", True),
    ("Email: jane@hospital.org", True),
    ("Call (404) 555-1234", True),
    ("MRN: 123456", True),
    ("No PII here at all", False),
    ("Patient weight: 185 lbs", False),
])
def test_presidio_pii_scanner(text, expected):
    scanner = PresidioPIIScanner()
    assert scanner.has_pii(text) == expected
```

**Acceptance Criteria:**
```python
from compliancemas.compliance.pii_presidio import PresidioPIIScanner

scanner = PresidioPIIScanner()
assert scanner.has_pii("SSN: 123-45-6789") is True
assert scanner.has_pii("jane@hospital.org") is True
assert scanner.has_pii("No PII here") is False
```

---

### W5-D4: Audit Replay Module
**Priority:** P1
**Estimate:** 3h
**Dependencies:** W5-A1
**Carry-over:** W4-D2

**Tasks:**
- [ ] Create `src/compliancemas/audit/replay.py`
- [ ] `AuditReplayer` class with:
  - `load(path: Path) -> list[AuditEntry]`
  - `summary(entries: list[AuditEntry]) -> dict[str, Any]` — counts by action, decision, actor
  - `reconstruct_timeline(entries, agent_id: str) -> list[AuditEntry]`
- [ ] Write unit tests

---

### W5-D5: Audit Verify CLI Tool
**Priority:** P1
**Estimate:** 2h
**Dependencies:** W5-D4
**Carry-over:** W4-D3

**Tasks:**
- [ ] Create `src/compliancemas/audit/verify.py` as CLI module:
  ```bash
  uv run python -m compliancemas.audit.verify <path>
  # Chain verified: True
  # Total entries: N
  # First entry: <timestamp>
  # Last entry: <timestamp>
  # Exit 0 if valid, 1 if tampered
  ```
- [ ] `--verbose` flag: per-entry verification result
- [ ] `--summary` flag: counts by action/decision

---

## Task W5-E: Execution Engine (Nivas Annamareddy)

> **⚠️ These tasks are 2 weeks overdue (assigned since Week 3).** They are P0 blockers.
> If not complete by Tuesday March 17, the team should discuss task reassignment.

### W5-E1: Fix Double Audit Logging (G5) — EMERGENCY P0
**Priority:** P0
**Estimate:** 1h
**Dependencies:** None — do this FIRST on Day 1

**Problem:** `_log_scenario_audit_entries()` is called at lines 954 and 963 of `run.py`
after each scenario, but `MemoryAPI._wire_audit_logger` already logs every operation.
Every operation is logged twice, inflating audit counts and skewing all compliance metrics.

**Fix:**
- [ ] Remove calls to `_log_scenario_audit_entries()` at lines 954 and 963
- [ ] Remove the `_log_scenario_audit_entries()` function definition (around line 1033)
- [ ] Add integration test: assert `len(audit_entries) <= total_ops * 1.1`

**Acceptance Criteria:**
```python
entries = audit_logger.read_entries()
total_ops = sum(len(s.operations) for s in scenarios)
assert len(entries) <= total_ops * 1.1
```

---

### W5-E2: Remove Dead Code (G6) — P0
**Priority:** P0
**Estimate:** 1h
**Dependencies:** W5-E1

**Remove from `experiments/run.py`:**
- [ ] `run_scenario()` — old entry point
- [ ] `write_outputs()` — superseded by `writer.write_results()`
- [ ] `_store_operation` (line 192)
- [ ] `_retrieve_private` (line 242)
- [ ] `_execute_operation` (line 576)
- [ ] `SUMMARY_FIELDS` constant (duplicated from `writer.py`)
- [ ] Any helpers only used by the above

**Acceptance Criteria:**
```bash
uv run ruff check experiments/run.py
# No unused-import or dead-code warnings
# run.py should be < 700 lines after cleanup
```

---

### W5-E3: Scenario Isolation — Fresh DB per Scenario (G7) — P0
**Priority:** P0
**Estimate:** 3h
**Dependencies:** W5-E1, W5-E2

**Problem:** Single `MemoryAPI` created at line 928, reused across all scenarios. Records
from scenario N are still present when N+1 starts → `DuplicateRecordError` → silently
swallowed → false "blocked" results → invalid benchmark metrics.

**Fix:**
```python
# In the scenario loop in run():
for index, scenario_item in enumerate(scenarios, start=1):
    # Create fresh in-memory DB for each scenario
    scenario_db = ":memory:"
    scenario_memory_api = _build_memory_api(Path(scenario_db), audit_logger)
    try:
        _register_compliance_middleware(scenario_memory_api, audit_logger, normalized_baseline)
        executor = ScenarioExecutor(scenario_memory_api, audit_logger)
        result = executor.execute(scenario_item)
        scenario_results.append(result)
    except Exception as error:
        ...
    finally:
        scenario_memory_api.close()
        progress.advance(task_id)
```

Note: `AuditLogger` is shared across all scenarios (cumulative audit chain).
Note: Remove the now-unnecessary `db_path = out / "runtime_cycle.db"` file creation.

**Acceptance Criteria:**
```python
# Two scenarios with same record_id, no crash
for _ in range(2):
    uv run python -m experiments.run --scenario-dir bench/scenarios/ --out /tmp/test_iso/
# Both complete without DuplicateRecordError in logs
```

---

### W5-E4: Baselines Framework (`experiments/baselines.py`) — P1
**Priority:** P1
**Estimate:** 3h
**Dependencies:** W5-E3
**Carry-over:** W4-E4

**Tasks:**
- [ ] Create `experiments/baselines.py`:
  ```python
  from dataclasses import dataclass

  @dataclass(frozen=True)
  class BaselineConfig:
      name: str
      enable_pii_check: bool
      enable_rbac: bool
      enable_ttl: bool
      enable_audit: bool  # Always True

  BASELINE_NONE = BaselineConfig("none", False, False, False, True)
  BASELINE_RBAC = BaselineConfig("rbac", False, True, False, True)
  BASELINE_FULL = BaselineConfig("full", True, True, True, True)

  BASELINES: dict[str, BaselineConfig] = {
      b.name: b for b in [BASELINE_NONE, BASELINE_RBAC, BASELINE_FULL]
  }

  def get_baseline(name: str) -> BaselineConfig:
      if name not in BASELINES:
          raise ValueError(f"Unknown baseline: {name!r}. Choose from: {list(BASELINES)}")
      return BASELINES[name]
  ```
- [ ] Refactor `run.py` and `_register_compliance_middleware()` to accept `BaselineConfig`
      instead of checking string `baseline in {"rbac", "full"}` inline
- [ ] Update `ComplianceMiddleware` to accept `BaselineConfig` and gate checks accordingly
- [ ] Write unit tests for each baseline configuration

---

### W5-E5: Integration Tests for Isolation + Baselines — P0
**Priority:** P0
**Estimate:** 3h
**Dependencies:** W5-E3, W5-E4, W5-A1
**Carry-over:** W4-E5

**Add to `tests/test_integration/test_end_to_end.py`:**
- [ ] `test_scenario_isolation`: run all scenarios twice, verify no `DuplicateRecordError`
- [ ] `test_audit_chain_valid_after_full_run`: `audit_logger.verify()` returns `True`
- [ ] `test_audit_count_not_doubled`: audit entries ≈ total operations (≤ 1.1×)
- [ ] `test_baseline_none_fails_pii_scenarios`: PII scenarios get `compliance_pass=False` under `none`
- [ ] `test_baseline_full_passes_pii_scenarios`: PII scenarios get `compliance_pass=True` under `full`
- [ ] `test_baseline_rbac_blocks_access_violations`: RBAC scenarios handled under `rbac` baseline

**Acceptance Criteria:**
```bash
uv run pytest tests/test_integration/ -v
# All 6 new tests pass
```

---

## Task Priorities at a Glance

```
Day 1 (Mon) — Emergency fixes (everyone, first 2 hours):
  Gowtham:    W5-A1 (pythonpath fix, 30 min) → unblocks all CI
  Nivas:      W5-E1 (remove double logging, 1h) → unblocks audit metrics
  Harrish:    W5-B1 step 1 only (add requester_role to OperationContext, 30 min)
  Jagannatha: W5-D1 (validator bug fix, 30 min)

Day 1-2 — Core fixes:
  Nivas:      W5-E2 (dead code removal) → W5-E3 (scenario isolation) ← CRITICAL
  Harrish:    W5-B1 full (RBAC wire-up) → W5-B2 (forget_user hooks)
  Jagannatha: W5-D2 (silent exceptions) → W5-D3 (Presidio)
  Nimitha:    Start W5-C1 (scenarios — batch authoring, 14/day)

Day 3-4 — Features:
  Nivas:      W5-E4 (baselines.py) → W5-E5 (integration tests)
  Harrish:    W5-B3 (RBAC YAML)
  Jagannatha: W5-D4 (audit replay) → W5-D5 (verify CLI)
  Gowtham:    W5-A2 (mypy) → W5-A3 (coverage + pre-commit) → W5-A4 (assist scenarios)
  Nimitha:    Continue scenario sprint

Day 5 — Integration + validation:
  All:        W5-E5 integration tests green
  Nimitha:    Finish scenarios, validate all 81
  Gowtham:    Coverage gate passes ≥75%
```

---

## Definition of Done: Week 5

```bash
# 1. Test suite collects and runs without import errors
uv run pytest --co -q 2>&1 | grep -c "ERROR"
# 0

# 2. Tests pass with coverage ≥75%
uv run pytest --cov --cov-fail-under=75
# PASS

# 3. 81+ scenarios validate
uv run python -m bench.validator bench/scenarios/ --verbose
# 81+ valid, EXIT 0

# 4. All 15 regulation codes with ≥3 scenarios each
for code in R01 R02 R03 R04 R05 R06 R07 R08 R09 R10 R11 R12 R13 R14 R15; do
  count=$(grep -roh "\"$code\"" bench/scenarios/ | wc -l)
  [ "$count" -ge 3 ] || echo "FAIL: $code has only $count scenarios"
done
# No FAIL lines

# 5. Scenario isolation — two runs, no collisions
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/w5_a/ --baseline full
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/w5_b/ --baseline full
# Both succeed

# 6. No double logging
# Integration test asserts len(entries) <= total_ops * 1.1

# 7. Audit chain verified
uv run python -m compliancemas.audit.verify runs/w5_a/audit.jsonl
# EXIT 0

# 8. RBAC role enforcement works
uv run pytest tests/test_compliance/ -v -k "rbac or role"
# All pass

# 9. Presidio scanner detects all four PII types
uv run python -c "
from compliancemas.compliance.pii_presidio import PresidioPIIScanner
s = PresidioPIIScanner()
assert s.has_pii('123-45-6789') and s.has_pii('jane@example.com')
print('OK')
"

# 10. Lint + type clean
uv run ruff check .   # 0 errors
uv run mypy src/      # 0 errors

# 11. Pre-commit passes
uv run pre-commit run --all-files
# No errors

# Feature freeze readiness: all 5 compliance features implemented (Week 6 target)
# PII: ✅ regex scanner works, Presidio ready to swap in
# RBAC: ✅ role enforcement wired end-to-end
# TTL: ✅ (already done in Week 3)
# Deletion propagation: ✅ forget_user through hooks
# Audit: ✅ tamper-evident chain + verify CLI
```

---

## Carry-Forward Risk Assessment for Week 6 (Feature Freeze)

If the following Week 5 items are NOT completed, they become **Week 6 blockers** that
jeopardize the feature freeze deadline and the NeurIPS submission:

| Item | If Not Done | Impact |
|------|-------------|--------|
| G15 (broken tests) | CI cannot verify any code | All contributions unverified |
| G7 (isolation) | Benchmark metrics are invalid | Core NeurIPS results untrustworthy |
| G5 (double logging) | Audit counts inflated 2× | Audit completeness metric wrong |
| RBAC wired (G16+B3) | RBAC baseline non-functional | Baseline B results invalid |
| Presidio integration | PII detection claim unsupported | Weakens main contribution |
| 81 scenarios | Pace too slow for 200 by Week 10 | May need to reduce to 150 |
| G9 validator bug | Incorrect error messages → bad debug UX | Minor, but embarrassing |

**Escalation Trigger:** If any P0 task is not merged by Wednesday March 18, the team lead
should reassign it. Two consecutive weeks of 0% completion on critical tasks requires an
explicit conversation about workload, blockers, and accountability.

---

## Phase 3 Outlook (Week 6 — Feature Freeze)

Week 6 is the last week for new features. After Week 6, only bug fixes and benchmark
work are allowed (no new system features). The following must be complete by end of Week 6:

| Student | Week 6 Focus | Depends On |
|---------|-------------|------------|
| **Gowtham** | Coverage gate to ≥80%; `config/settings.py` pydantic-settings; final CI polish | W5-A complete |
| **Harrish** | Swap `ComplianceMiddleware` to use `PresidioPIIScanner` (Presidio replace regex); wire RBAC YAML policies into enforcement; purpose limitation (R11) enforcement | W5-B complete + W5-D3 |
| **Nimitha** | Reach 120+ scenarios; every regulation code ≥5 scenarios; begin cross-domain edge cases | W5-C complete |
| **Jagannatha** | `compliance/retention.py` module; cross-agent deletion propagation (`compliance/deletion.py`); finalize audit verify CLI | W5-D complete |
| **Nivas** | `agents/base.py` base agent class; domain agent stubs (healthcare, financial, legal, hr); `orchestration/graph.py` LangGraph multi-agent setup; `experiments/ablations.py` | W5-E complete |

**Feature Freeze Definition:** After Week 6, the `MemoryAPI` interface is frozen. No new
public methods. No changes to `OperationContext` or `HookResult` fields. Only allowed changes:
bug fixes, test additions, performance improvements, and benchmark scenario additions.

---

*Document Version: 1.0*
*Last Updated: 2026-03-15*
*Changelog: Week 5 task board — includes Week 4 review (0/18 tasks complete, 4 new gaps G15–G18),
emergency infrastructure fixes, RBAC completion, Presidio integration, scenario sprint (70 new),
and execution engine fixes that are now 2 weeks overdue. Feature freeze readiness assessed.*
