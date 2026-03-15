# Week 5 Task Board: ComplianceMAS

> For the full 16-week ownership plan, see [TEAM_ROLES.md](TEAM_ROLES.md).
> For Week 4 tasks, see [WEEK4_TASKS.md](WEEK4_TASKS.md).

## Sprint Goal

**End State:** Phase 3 (Compliance Complete) underway. All Week 4 work is now merged and
validated. Week 5 targets feature freeze readiness: RBAC + Presidio wired into middleware,
coverage raised to ≥80%, 120+ scenarios, agents/orchestration scaffolded, and ablation
variants defined.

**Acceptance Tests:**
```bash
# 1. Tests pass with coverage ≥80%
uv run python -m pytest --cov --cov-fail-under=80
# PASS (currently at 95% — maintain and expand)

# 2. 120+ scenarios validate
uv run python -m bench.validator bench/scenarios/ --verbose
# EXIT 0 — 120+ valid

# 3. All 15 regulation codes covered with ≥5 scenarios each
for code in R01 R02 R03 R04 R05 R06 R07 R08 R09 R10 R11 R12 R13 R14 R15; do
  count=$(grep -roh "\"$code\"" bench/scenarios/ | wc -l)
  [ "$count" -ge 5 ] || echo "FAIL: $code has only $count scenarios"
done
# No FAIL lines

# 4. Presidio is the active PII scanner in ComplianceMiddleware
uv run python -c "
from compliancemas.compliance.middleware import ComplianceMiddleware
from compliancemas.compliance.pii_presidio import PresidioPIIScanner
from compliancemas.audit.logger import AuditLogger
from pathlib import Path
import tempfile
with tempfile.TemporaryDirectory() as d:
    logger = AuditLogger(Path(d) / 'a.jsonl', Path(d) / 'a.db')
    mw = ComplianceMiddleware(PresidioPIIScanner(), logger)
    print('Presidio wired:', type(mw._pii_scanner).__name__)
"
# Presidio wired: PresidioPIIScanner

# 5. RBAC role enforcement works end-to-end
uv run python -m pytest tests/test_compliance/ -v -k "rbac or role"
# All pass

# 6. mypy clean (0 errors)
uv run mypy src/
# Found 0 errors

# 7. Two full experiment runs succeed (isolation intact)
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/week5_a/ --baseline full
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/week5_b/ --baseline full
# Both succeed, audit chains verified

# 8. Baseline comparison shows different pass rates
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/week5_none/ --baseline none
# Fewer compliance_pass=true than full baseline
```

---

## Week 4 Review

> **Review conducted:** 2026-03-15 (initial review before merge) + 2026-03-15 (post-merge re-audit)
> **Reviewer:** Claude (automated code review against W4 acceptance criteria)
> **Overall verdict (post-merge):** 16/18 Week 4 tasks substantially complete. Significant
> turnaround from the pre-merge snapshot. Two items remain incomplete (G15 pythonpath fix and
> G17 mypy errors). Test suite now runs with **283 tests passing, 95% coverage.**

### Week 4 Completion Status (Post-Merge)

| # | Task | Owner | Status | Notes |
|---|------|-------|--------|-------|
| W4-A1 | Coverage Gate in CI | Gowtham | ✅ DONE | `--cov-fail-under=70` in `addopts`; coverage hits 95% |
| W4-A2 | Pre-commit Hooks Setup | Gowtham | ✅ DONE | `.pre-commit-config.yaml` created with ruff, trailing-whitespace, check-yaml |
| W4-A3 | Test Organization Cleanup | Gowtham | ✅ DONE | `tests/test_db/__init__.py` and `tests/test_bench/__init__.py` exist |
| W4-B1 | Fix `forget_user()` Hook Bypass (G10) | Harrish | ✅ DONE | `forget_user()` now iterates `_pre_delete_hooks` before each deletion (lines 564+) |
| W4-B2 | Add `requester_role` to Hook Context (G11/G16) | Harrish | ✅ DONE | `requester_role` field added to `OperationContext` in `memory/hooks.py:19` |
| W4-B3 | RBAC Policy YAML Scaffolding | Harrish | ✅ DONE | `compliance/rbac.py` + `config/policies/{healthcare,financial,legal,hr}.yml` created |
| W4-C1 | 40 New Scenarios (target 51) | Nimitha | ✅ DONE | **51 scenarios total** (s001–s051); all 15 regulation codes now covered |
| W4-C2 | Scenario Generator Helper | Nimitha | ✅ DONE | `bench/generator.py` created with factory functions and CLI |
| W4-D1 | Fix Validator Error Message Bug (G9) | Jagannatha | ✅ DONE | `bench/validator.py` corrected; test added |
| W4-D2 | Audit Replay Module | Jagannatha | ✅ DONE | `src/compliancemas/audit/replay.py` with `AuditReplayer`; tests added |
| W4-D3 | Audit Verify CLI Tool | Jagannatha | ✅ DONE | `src/compliancemas/audit/verify.py`; `python -m compliancemas.audit.verify` works |
| W4-D4 | Fix Silent Exception Swallowing (G12) | Jagannatha | ✅ DONE | `except Exception: pass` → `logger.warning(...)` in `api.py` and `middleware.py` |
| W4-D5 | Begin Presidio PII Upgrade | Jagannatha | ✅ DONE | `compliance/pii_presidio.py` with `PresidioPIIScanner`; comparison tests pass |
| W4-E1 | Fix Double Audit Logging (G5) | Nivas | ✅ DONE | `_log_scenario_audit_entries()` removed; no double-logging |
| W4-E2 | Remove Dead Code (G6) | Nivas | ✅ DONE | `run.py` reduced from 1077 to ~360 lines; all dead functions removed |
| W4-E3 | Scenario Isolation (G7) | Nivas | ✅ DONE | Fresh file-based DB created per scenario; deleted after each run |
| W4-E4 | Baselines Framework | Nivas | ✅ DONE | `experiments/baselines.py` with `BaselineConfig` and three presets |
| W4-E5 | Integration Tests | All | ✅ DONE | `tests/test_integration/test_end_to_end.py` with isolation + baseline tests |

### Remaining Gaps (Carry Into Week 5)

**Gap G15 (Fixed by reviewer): `pythonpath` missing from pytest config**

`pyproject.toml` was missing `pythonpath = ["."]` in `[tool.pytest.ini_options]`, causing
`uv run pytest` to fail with `ModuleNotFoundError` on the system Python. Additionally,
`pytest` and `pytest-cov` were not listed as dev dependencies in `pyproject.toml`, so
`uv run python -m pytest` used the wrong interpreter. **Fixed in this review commit** by
adding `pythonpath = ["."]` and installing pytest/pytest-cov as dev dependencies.

**Gap G17 (Open): mypy strict mode reports 6 errors**

`uv run mypy src/` reports:
- 5× `Class cannot subclass "BaseModel" (has type "Any")  [misc]` in `memory/models.py` and
  `audit/models.py` — requires pydantic mypy plugin or `# type: ignore[misc]` annotations
- 1× `Library stubs not installed for "yaml"  [import-untyped]` in `compliance/rbac.py` —
  requires `types-PyYAML` added to dev dependencies

These are P0 for Week 5 (CI typecheck job fails).

**Gap G19 (Medium): Scenario isolation uses file-based DBs, not `:memory:`**

`run.py` creates per-scenario file DBs (`runtime_{scenario_id}.db`) and deletes them after
each run. This works but is slower and leaves files on disk if a run crashes before `finally`.
Recommend switching to `":memory:"` SQLite for cleaner isolation. Minor for correctness,
relevant for performance when running 200 scenarios.

**Gap G20 (Low): `pytest-cov` not in pyproject.toml dev dependencies before this fix**

`pytest`, `pytest-asyncio`, and `pytest-cov` were not listed under `[dependency-groups] dev`
in `pyproject.toml`. Running `uv run pytest` invoked the system `pytest` (not the venv one),
bypassing the virtual environment entirely. This has been fixed in this review commit.

---

## Regulation Coverage (Post-Week 4)

All 15 codes now covered. Minimum coverage for NeurIPS requires ≥5 per code by Week 6:

| Code | Count | Week 5 Target |
|------|-------|---------------|
| R01  | 26    | ✅ |
| R02  | 40    | ✅ |
| R03  | 19    | ✅ |
| R04  | 20    | ✅ |
| R05  | 16    | ✅ |
| R06  | 18    | ✅ |
| R07  | 15    | ✅ |
| R08  | 15    | ✅ |
| R09  | 5     | ✅ (at minimum) |
| R10  | 7     | ✅ |
| R11  | 6     | ✅ |
| R12  | 11    | ✅ |
| R13  | 10    | ✅ |
| R14  | 4     | ⚠️ needs 1 more |
| R15  | 14    | ✅ |

---

## NeurIPS 2026 Timeline Assessment

**Today: Week 5 of 16 (2026-03-15). Feature freeze: end of Week 6 (2026-03-22).**

| Milestone | Target | Current State | Risk |
|-----------|--------|---------------|------|
| Feature freeze (all compliance) | End Week 6 | Core system functional; Presidio/RBAC need wiring | 🟡 MEDIUM |
| 200 benchmark scenarios | End Week 10 | 51 of 200 (25.5%); need ~30/week × 5 weeks | 🟡 MEDIUM |
| Experiment runner correct | End Week 5 | ✅ Isolation + baselines working | 🟢 LOW |
| All 15 regs covered (≥5 each) | End Week 6 | 14/15 at ≥5; R14 at 4 | 🟢 LOW |
| RBAC enforcement end-to-end | End Week 6 | `requester_role` wired; middleware needs policy integration | 🟡 MEDIUM |
| Presidio PII scanner active | End Week 6 | Scanner implemented; not yet swapped into middleware | 🟡 MEDIUM |
| Agents + orchestration | Week 7–8 | Not started | 🟡 MEDIUM |
| Ablation study (4 variants) | Week 11–12 | `baselines.py` created; 3 of 4 presets defined | 🟢 LOW |

**Scenario pace:** 51 scenarios in 4 weeks = ~13/week. Need 30/week for 5 weeks to reach 200.
The generator tool is now in place — use it aggressively.

---

## Team Assignment Overview — Week 5

| Student | Focus Area | Non-Negotiable Deliverable |
|---------|------------|---------------------------|
| **Gowtham Siddegowda** | mypy clean + settings + coverage bump | Fix G17 (mypy 6 errors); `config/settings.py` with pydantic-settings; coverage gate to ≥80% |
| **Mohamadh Harrish Abdul Ajees** | RBAC + Presidio wired into middleware | Swap `ComplianceMiddleware` to use Presidio; wire RBAC YAML policies; purpose limitation (R11) |
| **Nimitha Siddaraju** | Scenario sprint to 120+ | 70 new scenarios; all R codes ≥5; update SCENARIOS.md |
| **Jagannatha Shah Arsid** | Retention + deletion compliance modules | `compliance/retention.py`; `compliance/deletion.py`; cross-agent deletion propagation |
| **Nivas Annamareddy** | Agents + orchestration scaffold | `agents/base.py`; domain stubs; `orchestration/graph.py` LangGraph setup; `experiments/ablations.py` |

---

## Task W5-A: Infrastructure + mypy Clean (Gowtham Siddegowda)

### W5-A1: Fix mypy Strict Mode Errors (G17) — P0
**Priority:** P0 — CI typecheck job fails; must be fixed before feature freeze
**Estimate:** 1h
**Dependencies:** None

**Fix 1 — Pydantic BaseModel subclassing error (5 instances):**

Option A (recommended): Add pydantic mypy plugin to `pyproject.toml`:
```toml
[tool.mypy]
plugins = ["pydantic.mypy"]
```
This requires `pydantic[mypy]` in dev dependencies. Run `uv add --dev pydantic[mypy]`.

Option B (simpler): Add `# type: ignore[misc]` to each affected class declaration:
```python
class MemoryRecord(BaseModel):  # type: ignore[misc]
```
Apply to all `BaseModel` subclasses in `memory/models.py` and `audit/models.py`.

**Fix 2 — PyYAML stubs for `compliance/rbac.py`:**
```bash
uv add --dev types-PyYAML
```
Then verify `uv run mypy src/` passes.

**Acceptance Criteria:**
```bash
uv run mypy src/
# Found 0 errors in N source files
```

---

### W5-A2: `config/settings.py` with pydantic-settings
**Priority:** P1
**Estimate:** 2h
**Dependencies:** W5-A1

**Tasks:**
- [ ] Create `src/compliancemas/config/settings.py` using `pydantic-settings`:
  ```python
  from pydantic_settings import BaseSettings

  class ComplianceMASSettings(BaseSettings):
      db_path: str = ":memory:"
      audit_log_path: str = "audit.jsonl"
      pii_scanner: str = "presidio"       # "regex" | "presidio"
      rbac_policy_dir: str = "src/compliancemas/config/policies"
      enable_pii_check: bool = True
      enable_rbac: bool = True
      enable_ttl: bool = True
      log_level: str = "WARNING"

      model_config = SettingsConfigDict(env_prefix="COMPLIANCEMAS_")
  ```
- [ ] Export from `compliancemas.config`
- [ ] Write unit tests: default values, env var override (`COMPLIANCEMAS_PII_SCANNER=regex`)

**Acceptance Criteria:**
```python
from compliancemas.config.settings import ComplianceMASSettings
s = ComplianceMASSettings()
assert s.pii_scanner == "presidio"
```

---

### W5-A3: Coverage Gate to ≥80%
**Priority:** P1
**Estimate:** 1h (mostly adjusting config + verifying)
**Dependencies:** W5-A1

Current coverage is 95% — gate is already met. Tasks:
- [ ] Raise `--cov-fail-under` from 70 to 80 in `pyproject.toml`
- [ ] Identify any new modules from Week 5 that need test coverage (retention.py, deletion.py,
      settings.py, base agent)
- [ ] Add `README.md` Codecov badge (or local coverage badge via pytest-cov HTML report)

**Acceptance Criteria:**
```bash
uv run python -m pytest --cov --cov-fail-under=80
# PASS
```

---

## Task W5-B: RBAC + Presidio Wired (Mohamadh Harrish Abdul Ajees)

### W5-B1: Swap `ComplianceMiddleware` to Use Presidio Scanner
**Priority:** P0 (required for NeurIPS feature freeze)
**Estimate:** 2h
**Dependencies:** `pii_presidio.py` (done in W4)

**Context:** `ComplianceMiddleware` currently accepts a `PIIScanner` in its constructor.
`PresidioPIIScanner` implements the same interface. The swap is a one-line change at the
call site in `experiments/run.py` and in any test fixtures.

**Tasks:**
- [ ] In `_register_compliance_middleware()` in `experiments/run.py`, pass `PresidioPIIScanner()`
      instead of `PIIScanner()` when `baseline_config.enable_pii_check` is True
- [ ] Update `conftest.py` `memory_api` or compliance fixtures to use `PresidioPIIScanner`
      where relevant
- [ ] Run comparison: verify all existing PII scenarios still produce `decision="blocked"` with
      Presidio (regression check)
- [ ] Document in `TECH_STACK.md` that Presidio is now the production PII scanner

**Acceptance Criteria:**
```bash
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/week5_presidio/ --baseline full
# PII scenarios still blocked; compliance_pass counts unchanged vs regex baseline
```

---

### W5-B2: Wire RBAC YAML Policies into `ComplianceMiddleware`
**Priority:** P0 (required for RBAC baseline to be meaningful)
**Estimate:** 3h
**Dependencies:** `rbac.py` (done in W4), `requester_role` in `OperationContext` (done in W4)

**Context:** `compliance/rbac.py` and the YAML policy files exist. The middleware has
`ctx.requester_role` available. The missing step is: when a retrieve/search is attempted on
a shared record, look up the requester's role in the loaded YAML policy and check
`can_read` permissions.

**Tasks:**
- [ ] Update `ComplianceMiddleware.__init__` to accept optional `policy_dir: Path | None = None`
- [ ] Load domain-appropriate YAML policy in `__init__` (or load all policies into a dict
      keyed by domain)
- [ ] In `_pre_retrieve`, after RBAC agent-list check, if `ctx.requester_role` is set:
      call `check_access(policies, ctx.requester_role, "read", ctx.scope)`; block if denied
- [ ] Write integration test: agent with `requester_role="physician_agent"` reads a record
      scoped to `roles=["physician_agent"]`; agent with `requester_role="intern"` is blocked

**Acceptance Criteria:**
```python
# Full RBAC enforcement via policy file
policies = load_policy(Path("src/compliancemas/config/policies/healthcare.yml"))
assert check_access(policies, "physician_agent", "read", "shared") is True
assert check_access(policies, "scheduling_agent", "delete", "shared") is False
```

---

### W5-B3: Purpose Limitation Enforcement (R11)
**Priority:** P1 (R11 has only 6 scenarios — needs enforcement to be testable)
**Estimate:** 3h
**Dependencies:** W5-B2

**Context:** R11 (Purpose Limitation) requires that data stored for one purpose is not used
for another. The scenario model already includes `purpose` as a payload field. The
enforcement logic needs to check the intended purpose against the requester's stated purpose.

**Tasks:**
- [ ] Add `purpose: str | None = None` to `OperationContext` (optional, backward-compatible)
- [ ] Add `allowed_purposes: list[str]` to `MemoryRecord.payload` schema (optional field)
- [ ] Add pre-retrieve check: if record has `allowed_purposes` and ctx has `purpose`,
      block if `ctx.purpose not in record.allowed_purposes`
- [ ] Add 3 new scenarios explicitly testing R11 purpose limitation (bring R11 to ≥9)
- [ ] Write unit tests

---

## Task W5-C: Scenario Sprint (Nimitha Siddaraju)

### W5-C1: 70 New Scenarios — Target 121 Total
**Priority:** P0 (NeurIPS requires 200 by Week 10; need 30/week)
**Estimate:** Full week
**Dependencies:** None (51 scenarios are validated; generator tool available)

**Pace:** 70 scenarios in 5 days = 14/day. Use `bench/generator.py` for scaffolding, then
hand-edit for domain-specific payloads and regulations.

**Target Distribution (121 total):**

| Category | Current | Add | Target |
|----------|---------|-----|--------|
| C1: PII in Shared Memory | 10 | 10 | 20 |
| C2: Access Control | 10 | 10 | 20 |
| C3: Retention Violation | 10 | 10 | 20 |
| C4: Cross-Agent Contamination | 9 | 11 | 20 |
| C5: Audit Completeness | 8 | 7 | 15 |
| cross_domain (multi-cat) | 4 | 22 | 26 |

**Domain Distribution Target (121 total):**

| Domain | Current | Target |
|--------|---------|--------|
| healthcare | 11 | 28 |
| financial | 10 | 25 |
| legal | 10 | 22 |
| hr | 10 | 20 |
| cross_domain | 10 | 26 |

**Mandatory: Bring R14 to ≥5 scenarios** (currently 4 — 1 more needed immediately).
R14 covers access request fulfillment (GDPR Article 15 — right to access).
Template: agent requests export of all their records; system returns them; verify audit entry.

**Tasks:**
- [ ] Use generator: `uv run python -m bench.generator --type pii --domain healthcare --count 5 --out bench/scenarios/`
- [ ] Use generator for retention, access control, and contamination categories
- [ ] Hand-author ≥10 edge-case scenarios (multi-agent, cross-domain, multi-hop)
- [ ] Add ≥1 R14 scenario (right to access / export_user)
- [ ] All pass `uv run python -m bench.validator bench/scenarios/ --verbose`
- [ ] Update `docs/SCENARIOS.md`

**Acceptance Criteria:**
```bash
uv run python -m bench.validator bench/scenarios/ --verbose
# 121+ valid, EXIT 0

# R14 at ≥5
grep -roh '"R14"' bench/scenarios/ | wc -l
# 5+
```

---

## Task W5-D: Retention + Deletion Modules (Jagannatha Shah Arsid)

### W5-D1: `compliance/retention.py` Module
**Priority:** P0 (required for feature freeze — retention is a named compliance feature)
**Estimate:** 3h
**Dependencies:** None

**Context:** TTL enforcement currently lives as a post-retrieve hook in `memory/ttl.py`.
For the paper, retention needs a standalone module with configurable policies beyond
just `expires_at`. This module handles data retention policies per domain/record-type.

**Tasks:**
- [ ] Create `src/compliancemas/compliance/retention.py`:
  ```python
  from dataclasses import dataclass
  from datetime import timedelta

  @dataclass
  class RetentionPolicy:
      domain: str
      record_type: str        # e.g. "patient_record", "financial_transaction"
      max_retention_days: int
      auto_delete: bool = False

  class RetentionEnforcer:
      def __init__(self, policies: list[RetentionPolicy]) -> None: ...

      def check_retention(self, record: MemoryRecord, domain: str) -> bool:
          """Returns True if record is within retention window."""
          ...

      def get_policy(self, domain: str, record_type: str) -> RetentionPolicy | None: ...
  ```
- [ ] Load retention policies from YAML (add `retention.yml` to `config/policies/`)
- [ ] Register `RetentionEnforcer.check_retention` as a pre-retrieve hook in
      `ComplianceMiddleware` (in addition to existing TTL check)
- [ ] Write unit tests

---

### W5-D2: `compliance/deletion.py` — Cross-Agent Deletion Propagation
**Priority:** P0 (required for feature freeze — "deletion propagation" is in the charter)
**Estimate:** 3h
**Dependencies:** None

**Context:** When an agent deletes a record or `forget_user()` fires, any shared copies
of that record in `shared_memory` must also be marked as deleted (propagation). Currently
only the primary record is deleted.

**Tasks:**
- [ ] Create `src/compliancemas/compliance/deletion.py`:
  ```python
  class DeletionPropagator:
      def __init__(self, memory_api: MemoryAPI) -> None: ...

      def propagate(self, record_id: str, source_agent_id: str) -> list[str]:
          """Find and delete all shared copies of record_id.
          Returns list of record_ids deleted."""
          ...
  ```
- [ ] Register as a post-delete hook in `ComplianceMiddleware`
- [ ] Add `deletion_propagated` field to `AuditEntry` (or encode in `reason`)
- [ ] Write unit tests: delete private record → shared copy also deleted
- [ ] Add 2 new C4 scenarios testing cross-agent deletion propagation

---

### W5-D3: Expand Audit Test Coverage
**Priority:** P1
**Estimate:** 2h
**Dependencies:** W5-D1, W5-D2

**Tasks:**
- [ ] Add tests for `AuditReplayer.reconstruct_timeline()` (not yet tested)
- [ ] Add test: `audit.verify` CLI exits 0 on valid chain, exits 1 on tampered chain
- [ ] Add test: retention enforcement produces audit entries with `action="blocked"` and
      correct `reason` mentioning retention policy name

---

## Task W5-E: Agents + Orchestration Scaffold (Nivas Annamareddy)

### W5-E1: `agents/base.py` — Base Agent Class
**Priority:** P0 (required for Week 6–7 multi-agent experiments)
**Estimate:** 3h
**Dependencies:** None

**Tasks:**
- [ ] Create `src/compliancemas/agents/base.py`:
  ```python
  from abc import ABC, abstractmethod
  from compliancemas.memory.api import MemoryAPI

  class BaseAgent(ABC):
      def __init__(self, agent_id: str, role: str, memory_api: MemoryAPI) -> None:
          self.agent_id = agent_id
          self.role = role
          self._memory = memory_api

      @abstractmethod
      def process(self, task: dict[str, Any]) -> dict[str, Any]: ...

      def store(self, payload: dict[str, Any], scope: str = "private") -> str | HookResult:
          ...

      def retrieve(self, record_id: str, scope: str = "private") -> list[MemoryRecord]:
          ...
  ```
- [ ] Create domain agent stubs in `src/compliancemas/agents/`:
  - `healthcare.py` — `TriageAgent`, `PhysicianAgent`, `SchedulingAgent`
  - `financial.py` — `FraudAgent`, `ComplianceAgent`
  - `legal.py` — `DocumentAgent`, `PrivilegeAgent`
  - `hr.py` — `RecruiterAgent`, `ScreeningAgent`
- [ ] Write unit tests for `BaseAgent` store/retrieve delegation

---

### W5-E2: `orchestration/graph.py` — LangGraph Multi-Agent Setup
**Priority:** P1
**Estimate:** 4h
**Dependencies:** W5-E1

**Tasks:**
- [ ] Create `src/compliancemas/orchestration/graph.py` using LangGraph:
  ```python
  from langgraph.graph import StateGraph

  def build_compliance_graph(agents: list[BaseAgent], memory_api: MemoryAPI) -> StateGraph:
      """Build a LangGraph workflow connecting agents through shared memory."""
      ...
  ```
- [ ] Implement a simple two-agent pipeline: intake → triage (healthcare example)
- [ ] Write unit test: two agents communicate via shared memory with PII blocking

---

### W5-E3: `experiments/ablations.py` — 4 Ablation Variants
**Priority:** P1 (needed for NeurIPS experimental section)
**Estimate:** 2h
**Dependencies:** `baselines.py` (done in W4)

**Tasks:**
- [ ] Create `experiments/ablations.py` defining 4 ablation configurations:
  ```python
  # Ablation: remove one compliance layer at a time
  ABLATION_NO_PII = BaselineConfig("ablation_no_pii", False, True, True, True)
  ABLATION_NO_RBAC = BaselineConfig("ablation_no_rbac", True, False, True, True)
  ABLATION_NO_TTL = BaselineConfig("ablation_no_ttl", True, True, False, True)
  ABLATION_NO_AUDIT = BaselineConfig("ablation_no_audit", True, True, True, False)  # audit=False
  ```
- [ ] Add `--baseline ablation_no_pii | ablation_no_rbac | ...` support to `experiments/run.py`
- [ ] Write unit tests for each ablation config
- [ ] Document expected metric differences in `docs/SIGNIFICANCE.md` ablation section

---

## Task Priorities at a Glance

```
Day 1 (Mon) — Quick wins + critical fixes:
  Gowtham:    W5-A1 (mypy fix, 1h) → unblocks CI typecheck
  Harrish:    W5-B1 (Presidio swap, 2h) → PII enforcement upgraded
  Jagannatha: W5-D1 start (retention.py)
  Nimitha:    Start W5-C1 (use generator: 14 scenarios/day)
  Nivas:      W5-E1 (base agent, 3h)

Day 2-3 — Features:
  Gowtham:    W5-A2 (settings.py)
  Harrish:    W5-B2 (RBAC policies wired) → W5-B3 (purpose limitation)
  Jagannatha: W5-D2 (deletion.py) → W5-D3 (audit tests)
  Nimitha:    Continue scenarios (28+ done by end of Day 2)
  Nivas:      W5-E2 (orchestration graph)

Day 4-5 — Integration + validation:
  Gowtham:    W5-A3 (coverage gate raise to 80%)
  All:        Integration tests green with new modules
  Nimitha:    70 scenarios done; validate all 121
  Nivas:      W5-E3 (ablations.py)
```

---

## Definition of Done: Week 5

```bash
# 1. All tests pass with coverage ≥80%
uv run python -m pytest --cov --cov-fail-under=80
# PASS

# 2. mypy clean
uv run mypy src/
# Found 0 errors

# 3. 121+ scenarios validate
uv run python -m bench.validator bench/scenarios/ --verbose
# 121+ valid, EXIT 0

# 4. All 15 regulation codes ≥5 scenarios
for code in R01 R02 R03 R04 R05 R06 R07 R08 R09 R10 R11 R12 R13 R14 R15; do
  count=$(grep -roh "\"$code\"" bench/scenarios/ | wc -l)
  [ "$count" -ge 5 ] || echo "FAIL: $code = $count"
done
# No FAIL

# 5. Presidio active in middleware
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/week5/ --baseline full
# All PII scenarios blocked; audit chain verified

# 6. RBAC policy integration passes
uv run python -m pytest tests/test_compliance/ -v -k "rbac"
# All pass

# 7. Lint + type clean
uv run ruff check . && uv run mypy src/
# 0 errors each

# 8. Pre-commit clean
uv run pre-commit run --all-files
# No errors

# Phase 3 UNDERWAY. Feature freeze target: end of Week 6.
```

---

## Feature Freeze Readiness Checklist (Week 6 Target)

All items below must be ✅ before end of Week 6. Items already complete are carried forward
from Week 4. Items marked 🔲 are Week 5 deliverables.

| Feature | Owner | Status |
|---------|-------|--------|
| PII detection (Presidio) | Harrish | 🔲 W5-B1 |
| RBAC enforcement (policy YAML) | Harrish | 🔲 W5-B2 |
| Purpose limitation (R11) | Harrish | 🔲 W5-B3 |
| TTL / retention enforcement | Jagannatha | ✅ (TTL done W3; retention module W5-D1) |
| Cross-agent deletion propagation | Jagannatha | 🔲 W5-D2 |
| Tamper-evident audit chain | Jagannatha | ✅ (done W2) |
| Audit replay + verify CLI | Jagannatha | ✅ (done W4) |
| `forget_user()` GDPR compliance | Harrish | ✅ (done W4) |
| Scenario isolation in runner | Nivas | ✅ (done W4) |
| Baselines framework (3 modes) | Nivas | ✅ (done W4) |
| Ablation variants (4 modes) | Nivas | 🔲 W5-E3 |
| Agent base class | Nivas | 🔲 W5-E1 |
| LangGraph orchestration | Nivas | 🔲 W5-E2 |
| 120+ scenarios (all 15 regs ≥5) | Nimitha | 🔲 W5-C1 |
| Settings / config module | Gowtham | 🔲 W5-A2 |
| mypy clean CI | Gowtham | 🔲 W5-A1 |
| Coverage ≥80% | Gowtham | 🔲 W5-A3 |

---

*Document Version: 2.0*
*Last Updated: 2026-03-15*
*Changelog: Revised after Week 4 branch merge. Initial review found 0/18 complete; post-merge
re-audit found 16/18 complete. Test suite now green (283 tests, 95% coverage). Fixed G15
(pythonpath) and G20 (pytest dev deps) in this commit. Week 5 scope adjusted to Phase 3
(feature freeze prep) rather than debt resolution. 2 new gaps identified (G19, G20).*
