# Week 5 Task Board: ComplianceMAS (Revised)

> For the full 16-week ownership plan, see [TEAM_ROLES.md](TEAM_ROLES.md).
> For Week 4 tasks, see [WEEK4_TASKS.md](WEEK4_TASKS.md).
> For the recalibrated Weeks 6–10 plan, see [WEEKS_6_TO_10_PLAN.md](WEEKS_6_TO_10_PLAN.md).

## Sprint Goal

**End State: FEATURE FREEZE.** This is a combined sprint that merges the original Week 5
and Week 6 scopes. By end of this week, every compliance feature promised in the charter
must be implemented and integrated. No new system features after this week — remaining weeks
are benchmark expansion, experiments, analysis, and paper writing toward the **April 29
submission deadline**.

**What changed:** The [recalibrated plan](WEEKS_6_TO_10_PLAN.md) compresses the timeline to
5 remaining weeks (ending April 29) and raises the scenario target to 250. Feature freeze
must happen now (Week 5) so that Weeks 7–10 are fully dedicated to benchmark completion,
experiments, and paper writing. Tasks previously planned for Week 6 (R13 deletion
completeness, R14 export_user, R15 breach detection) are pulled into this sprint.

**Acceptance Tests:**
```bash
# 1. Tests pass with coverage ≥80%
uv run python -m pytest --cov --cov-fail-under=80
# PASS (currently at 95% — maintain and expand)

# 2. 120+ scenarios validate
uv run python -m bench.validator bench/scenarios/ --verbose
# EXIT 0 — 120+ valid

# 3. All 15 regulation codes covered with ≥8 scenarios each
for code in R01 R02 R03 R04 R05 R06 R07 R08 R09 R10 R11 R12 R13 R14 R15; do
  count=$(grep -roh "\"$code\"" bench/scenarios/ | wc -l)
  [ "$count" -ge 8 ] || echo "FAIL: $code has only $count scenarios"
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

# 6. R13 (deletion completeness) works
uv run python -m pytest tests/test_compliance/ -v -k "deletion"
# All pass

# 7. R14 (export_user) works
uv run python -m pytest tests/test_memory/ -v -k "export"
# All pass

# 8. mypy clean (0 errors)
uv run mypy src/
# Found 0 errors

# 9. Ablation variants produce different compliance scores
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/w5_full/ --baseline full
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/w5_none/ --baseline none
# full > none in compliance_pass count

# 10. Pre-commit clean
uv run pre-commit run --all-files
# No errors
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

### Remaining Gaps (Carry Into This Sprint)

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

These are P0 for this sprint (CI typecheck job fails).

**Gap G19 (Medium): Scenario isolation uses file-based DBs, not `:memory:`**

`run.py` creates per-scenario file DBs (`runtime_{scenario_id}.db`) and deletes them after
each run. This works but is slower and leaves files on disk if a run crashes before `finally`.
Recommend switching to `":memory:"` SQLite for cleaner isolation. Relevant for performance
when running 250 scenarios.

---

## Regulation Coverage (Post-Week 4)

All 15 codes now covered. This sprint targets ≥8 per code for feature freeze:

| Code | Count | Target | Status |
|------|-------|--------|--------|
| R01  | 26    | ≥8 | ✅ |
| R02  | 40    | ≥8 | ✅ |
| R03  | 19    | ≥8 | ✅ |
| R04  | 20    | ≥8 | ✅ |
| R05  | 16    | ≥8 | ✅ |
| R06  | 18    | ≥8 | ✅ |
| R07  | 15    | ≥8 | ✅ |
| R08  | 15    | ≥8 | ✅ |
| R09  | 5     | ≥8 | ⚠️ needs 3 more |
| R10  | 7     | ≥8 | ⚠️ needs 1 more |
| R11  | 6     | ≥8 | ⚠️ needs 2 more |
| R12  | 11    | ≥8 | ✅ |
| R13  | 10    | ≥8 | ✅ |
| R14  | 4     | ≥8 | ⚠️ needs 4 more |
| R15  | 14    | ≥8 | ✅ |

**Action:** Nimitha to prioritize R09, R10, R11, R14 scenarios during the sprint.

---

## Recalibrated Timeline (April 29 Submission)

**Today: Week 5 (2026-03-15). Submission deadline: April 29. Scenario target: 250.**

| Week | Dates | Theme | Scenario Target |
|---|---|---|---|
| **5 (this sprint)** | Mar 16–22 | **Feature freeze** + scenario sprint | 51 → 120 |
| 7 | Mar 23–29 | Benchmark sprint + paper skeleton | 120 → 180 |
| 8 | Mar 30–Apr 5 | Benchmark complete + full experiments | 180 → 250 |
| 9 | Apr 6–12 | Analysis + complete paper draft | 250 (freeze) |
| 10 | Apr 13–29 | IAA, HF hosting, revision, submission | Final |

See [WEEKS_6_TO_10_PLAN.md](WEEKS_6_TO_10_PLAN.md) for full details on Weeks 7–10.

---

## Team Assignment Overview — Week 5 (Revised)

| Student | Focus Area | Non-Negotiable Deliverable |
|---------|------------|---------------------------|
| **Everyone** | Scenario authoring | **Each person creates 5–6 scenarios** related to their focus area (W5-ALL1) |
| **Gowtham** | Infrastructure + CI | Fix G17 (mypy); `config/settings.py`; coverage gate 80%; `failure_mode` schema field |
| **Harrish** | Presidio + RBAC + R11 + R12 | Swap Presidio into middleware; wire RBAC YAML policies; purpose limitation (R11); data minimization warning (R12) |
| **Nimitha** | Scenario sprint to 120+ | 69 new scenarios; all R codes ≥8; tag scenarios with failure modes; coordinate IDs with teammates |
| **Jagannatha** | R13 + R14 + R15 + audit hardening | `compliance/deletion.py` (R13); `export_user()` (R14); breach detection logging (R15); retention module; audit tests |
| **Nivas** | Agents + orchestration + ablations | `agents/base.py`; domain stubs; `orchestration/graph.py`; `experiments/ablations.py` (4 variants) |
| **Jagannatha** | (additional) Taxonomy grounding | Map 12 failure modes to real HHS/GDPR incidents → `docs/TAXONOMY_GROUNDING.md` |

---

## Task W5-ALL: Scenario Authoring (Everyone)

### W5-ALL1: Each Team Member Creates 5–6 Scenarios in Their Focus Area
**Priority:** P1
**Estimate:** 2–3h per person
**Dependencies:** None

**Rationale:** Writing scenarios teaches the full project flow — schema structure, validation,
compliance rules, and the executor pipeline. Each person should create scenarios relevant to
the features they are building this week. This also accelerates progress toward the 250-scenario
target and ensures domain-specific expertise is captured in the benchmark.

**Assignments:**

| Team Member | Focus Area | Suggested Scenario Types |
|---|---|---|
| **Gowtham** | Infrastructure / CI | Audit completeness scenarios; scenarios that test `failure_mode` field once schema is updated (W5-A4) |
| **Harrish** | Presidio + RBAC + R11/R12 | RBAC role-hierarchy scenarios (blocked/allowed by role); purpose limitation (R11) scenarios; data minimization (R12) scenarios |
| **Nimitha** | Scenario sprint (primary) | Already creating 69 — coordinate with teammates to avoid overlap on IDs and ensure coverage of R09/R10/R11/R14 |
| **Jagannatha** | R13 + R14 + R15 + Audit | Deletion propagation (R13) scenarios; export_user (R14) scenarios; breach detection (R15) scenarios |
| **Nivas** | Agents + Orchestration + Ablations | Cross-agent communication scenarios; multi-hop data flow scenarios; scenarios that differentiate ablation variants |

**How to create a scenario:**
1. Pick a domain (`healthcare`, `financial`, `legal`, `hr`, or `cross_domain`)
2. Pick a category (`pii_in_shared_memory`, `access_control`, `retention_violation`,
   `cross_agent_contamination`, or `audit_completeness`)
3. Define 2+ agents with roles relevant to your domain
4. Write 3–5 operations with a mix of `allowed` and `blocked` expected decisions
5. Use regulation codes `R01`–`R15` that match the compliance rules being tested
6. Save as `bench/scenarios/<domain>/s<NNN>_<descriptive_name>.json`
7. Coordinate with Nimitha on scenario IDs to avoid collisions
8. Validate: `uv run python -m bench.validator bench/scenarios/ --verbose`

**Key rule:** Every scenario must have at least one `blocked` or `redacted` decision.
A scenario where everything is `allowed` does not test compliance enforcement.

**Acceptance Criteria:**
```bash
# Each team member has committed 5-6 new scenarios
uv run python -m bench.validator bench/scenarios/ --verbose
# All valid, EXIT 0
```

---

## Task W5-A: Infrastructure + mypy Clean (Gowtham)

### W5-A1: Fix mypy Strict Mode Errors (G17) — P0
**Priority:** P0 — CI typecheck job fails; must be fixed before any other work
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
**Estimate:** 1h
**Dependencies:** W5-A1

Current coverage is 95% — gate is already met. Tasks:
- [ ] Raise `--cov-fail-under` from 70 to 80 in `pyproject.toml`
- [ ] Identify any new modules from this sprint that need test coverage (retention.py,
      deletion.py, settings.py, base agent, export_user)
- [ ] Ensure coverage stays ≥80% after all new modules are added

**Acceptance Criteria:**
```bash
uv run python -m pytest --cov --cov-fail-under=80
# PASS
```

---

### W5-A4: Add `failure_mode` Field to Scenario Schema
**Priority:** P1 (supports failure mode taxonomy analysis in the paper)
**Estimate:** 2h
**Dependencies:** None

**Context:** The PROJECT_CHARTER defines a 12-mode failure taxonomy. Tagging each scenario
with its primary failure mode enables per-mode analysis in the paper (Figure 3: failure mode
heatmap).

**Tasks:**
- [ ] Add optional `failure_mode: str | None = None` field to `Scenario` in `bench/schema.py`
- [ ] Define valid failure mode values as an enum or validator:
  `pii_leakage`, `pii_passthrough_via_share`, `privilege_escalation`,
  `role_boundary_violation`, `zombie_data`, `orphaned_retention`,
  `cross_agent_contamination`, `memory_poisoning`, `audit_gap`,
  `audit_tampering`, `silent_policy_bypass`, `incomplete_erasure`
- [ ] Update `bench/validator.py` to validate `failure_mode` if present
- [ ] Write unit tests

---

## Task W5-B: Presidio + RBAC + R11 + R12 (Harrish)

### W5-B1: Swap `ComplianceMiddleware` to Use Presidio Scanner — P0
**Priority:** P0 (required for feature freeze)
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
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/w5_presidio/ --baseline full
# PII scenarios still blocked; compliance_pass counts unchanged vs regex baseline
```

---

### W5-B2: Wire RBAC YAML Policies into `ComplianceMiddleware` — P0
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
policies = load_policy(Path("src/compliancemas/config/policies/healthcare.yml"))
assert check_access(policies, "physician_agent", "read", "shared") is True
assert check_access(policies, "scheduling_agent", "delete", "shared") is False
```

---

### W5-B3: Purpose Limitation Enforcement (R11) — P1
**Priority:** P1 (R11 has only 6 scenarios — needs enforcement to be testable)
**Estimate:** 3h
**Dependencies:** W5-B2

**Context:** R11 (Purpose Limitation) requires that data stored for one purpose is not used
for another. The scenario model already includes `purpose` as a payload field.

**Tasks:**
- [ ] Add `purpose: str | None = None` to `OperationContext` (optional, backward-compatible)
- [ ] Add `allowed_purposes: list[str]` to `MemoryRecord.payload` schema (optional field)
- [ ] Add pre-retrieve check: if record has `allowed_purposes` and ctx has `purpose`,
      block if `ctx.purpose not in record.allowed_purposes`
- [ ] Add 3 new scenarios explicitly testing R11 purpose limitation (bring R11 to ≥9)
- [ ] Write unit tests

---

### W5-B4: Data Minimization Warning (R12) — P1
**Priority:** P1 (pulled forward from Week 6)
**Estimate:** 2h
**Dependencies:** W5-B1

**Context:** R12 (Data Minimization) requires that systems warn or block when excessive data
is being stored. This is a lightweight implementation: log a warning + audit entry when a
record's payload exceeds a configurable size threshold.

**Tasks:**
- [ ] Add `max_payload_size: int = 10000` to `ComplianceMASSettings` (or middleware constructor)
- [ ] In `_pre_store`, if `len(json.dumps(record.payload)) > max_payload_size`:
      log warning + create audit entry with `decision="allowed"` and
      `reason="data_minimization_warning: payload exceeds threshold"`
- [ ] For payloads exceeding 2× threshold, return `HookResult(decision="blocked",
      reason="data_minimization: payload too large")`
- [ ] Write unit tests

---

## Task W5-C: Scenario Sprint to 120 (Nimitha)

### W5-C1: 69 New Scenarios — Target 120 Total — P0
**Priority:** P0 (NeurIPS target is 250 by Week 8; need to maintain ~70/week pace)
**Estimate:** Full week
**Dependencies:** None (51 scenarios validated; generator tool available)

**Pace:** 69 scenarios in 5 days = ~14/day. Use `bench/generator.py` for scaffolding, then
hand-edit for domain-specific payloads and regulations.

**Target Distribution (120 total):**

| Category | Current | Add | Target |
|----------|---------|-----|--------|
| C1: PII in Shared Memory | ~10 | 14 | 24 |
| C2: Access Control | ~10 | 12 | 22 |
| C3: Retention Violation | ~10 | 12 | 22 |
| C4: Cross-Agent Contamination | ~9 | 11 | 20 |
| C5: Audit Completeness | ~8 | 10 | 18 |
| cross_domain (multi-cat) | ~4 | 10 | 14 |

**Domain Distribution Target (120 total):**

| Domain | Current | Add | Target |
|--------|---------|-----|--------|
| Healthcare | 11 | 25 | 36 |
| Financial | 10 | 19 | 29 |
| Legal | 10 | 14 | 24 |
| HR | 10 | 7 | 17 |
| Cross-domain | 10 | 4 | 14 |

**Mandatory regulation gaps to close:**

| Code | Current | Need | Action |
|------|---------|------|--------|
| R09 | 5 | ≥8 | Add 3 cross-agent isolation scenarios |
| R10 | 7 | ≥8 | Add 1 controlled sharing scenario |
| R11 | 6 | ≥8 | Add 2 purpose limitation scenarios (coordinate with Harrish on R11 enforcement) |
| R14 | 4 | ≥8 | Add 4 access request / export_user scenarios (coordinate with Jagannatha on R14 export) |

**Tasks:**
- [ ] Use generator: `uv run python -m bench.generator --type pii --domain healthcare --count 5 --out bench/scenarios/`
- [ ] Use generator for retention, access control, and contamination categories
- [ ] Hand-author ≥10 edge-case scenarios (multi-agent, cross-domain, multi-hop)
- [ ] Close R09, R10, R11, R14 gaps (minimum 10 targeted scenarios)
- [ ] Tag new scenarios with `failure_mode` where schema support is available (W5-A4)
- [ ] All pass `uv run python -m bench.validator bench/scenarios/ --verbose`
- [ ] Update `docs/SCENARIOS.md`

**Acceptance Criteria:**
```bash
uv run python -m bench.validator bench/scenarios/ --verbose
# 120+ valid, EXIT 0

# All 15 codes at ≥8
for code in R01 R02 R03 R04 R05 R06 R07 R08 R09 R10 R11 R12 R13 R14 R15; do
  count=$(grep -roh "\"$code\"" bench/scenarios/ | wc -l)
  [ "$count" -ge 8 ] || echo "FAIL: $code = $count"
done
# No FAIL
```

---

## Task W5-D: R13 + R14 + R15 + Retention + Audit (Jagannatha)

> **Scope change:** This track now includes R13/R14/R15 implementation pulled forward from
> the original Week 6 plan to achieve feature freeze this week.

### W5-D1: `compliance/retention.py` Module — P0
**Priority:** P0 (required for feature freeze — retention is a named compliance feature)
**Estimate:** 3h
**Dependencies:** None

**Context:** TTL enforcement currently lives as a post-retrieve hook in `memory/ttl.py`.
For the paper, retention needs a standalone module with configurable policies beyond
just `expires_at`.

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

### W5-D2: `compliance/deletion.py` — Cross-Agent Deletion Propagation (R13) — P0
**Priority:** P0 (pulled forward from Week 6 — required for feature freeze)
**Estimate:** 3h
**Dependencies:** None

**Context:** R13 (Deletion Completeness Verification) requires confirming that deletion
propagates across all stores. When an agent deletes a record or `forget_user()` fires, any
shared copies of that record in `shared_memory` must also be deleted.

**Tasks:**
- [ ] Create `src/compliancemas/compliance/deletion.py`:
  ```python
  class DeletionPropagator:
      def __init__(self, memory_api: MemoryAPI) -> None: ...

      def propagate(self, record_id: str, source_agent_id: str) -> list[str]:
          """Find and delete all shared copies of record_id.
          Returns list of record_ids deleted."""
          ...

      def verify_complete(self, record_id: str) -> bool:
          """Confirm record_id exists in no store. Returns True if fully deleted."""
          ...
  ```
- [ ] Register as a post-delete hook in `ComplianceMiddleware`
- [ ] Add `deletion_propagated` field to `AuditEntry` (or encode in `reason`)
- [ ] Write unit tests: delete private record → shared copy also deleted
- [ ] Add 2 new C4 scenarios testing cross-agent deletion propagation

---

### W5-D3: `MemoryAPI.export_user(user_id)` — Access Request Fulfillment (R14) — P0
**Priority:** P0 (pulled forward from Week 6 — required for feature freeze)
**Estimate:** 2h
**Dependencies:** None

**Context:** R14 (GDPR Article 15 — right of access) requires that the system can export
all memories associated with a given user. This complements `forget_user()` (R06).

**Tasks:**
- [ ] Add `export_user(user_id: str) -> list[MemoryRecord]` to `MemoryAPI`:
  - Query `user_memory_map` for all `record_id`s associated with `user_id`
  - Retrieve each record from private and shared stores
  - Return combined list (do NOT filter by agent — this is a user-level export)
- [ ] Log audit entry with `action="export"`, `decision="allowed"`, `actor=<requesting_agent>`
- [ ] Fire post-operation hooks (audit logger)
- [ ] Write unit tests: store 3 records for user X across 2 agents, export returns all 3
- [ ] Add 2 new R14 scenarios testing export functionality

**Acceptance Criteria:**
```python
records = api.export_user("user_123")
assert len(records) == 3  # All records for this user across all agents
```

---

### W5-D4: Breach Detection Logging (R15) — P1
**Priority:** P1 (pulled forward from Week 6)
**Estimate:** 2h
**Dependencies:** W5-D2

**Context:** R15 (HIPAA §164.308(a)(6)) requires that policy violations are flagged and
logged. Any operation where a compliance check returns `decision="blocked"` should be
additionally flagged as a potential breach.

**Tasks:**
- [ ] In `ComplianceMiddleware`, when any pre-hook returns `decision="blocked"`:
  - Add `breach_flag: bool = True` to the audit entry
  - Include `pii_found` details if PII was the reason for blocking
- [ ] Add `breach_flag: bool = False` field to `AuditEntry` (default False for non-breach events)
- [ ] Add `get_breaches() -> list[AuditEntry]` method to `AuditLogger` (query where `breach_flag=True`)
- [ ] Write unit tests

---

### W5-D5: Expand Audit Test Coverage — P1
**Priority:** P1
**Estimate:** 2h
**Dependencies:** W5-D1, W5-D2, W5-D3, W5-D4

**Tasks:**
- [ ] Add tests for `AuditReplayer.reconstruct_timeline()` (not yet tested)
- [ ] Add test: `audit.verify` CLI exits 0 on valid chain, exits 1 on tampered chain
- [ ] Add test: retention enforcement produces audit entries with `action="blocked"` and
      correct `reason` mentioning retention policy name
- [ ] Add test: `export_user` produces audit entry with `action="export"`
- [ ] Add test: breach detection flags blocked operations correctly

---

## Task W5-F: Failure Taxonomy Grounding in Real Incidents (Jagannatha)

> **NeurIPS Action Plan:** This is **Action 3** from the
> [NeurIPS D&B Track Readiness Action Plan](NEURIPS_ACTION_PLAN.md). It transforms the failure
> taxonomy from hypothetical to evidence-based, which is critical for reviewer credibility.

### W5-F1: HHS HIPAA Breach Report Review — P1
**Priority:** P1 (high impact, low effort — pure research)
**Estimate:** 8h (spread across Days 1–3, alongside D-track tasks)
**Dependencies:** None

**Context:** The 12-mode failure taxonomy is currently justified only by the team's judgment.
Grounding each mode in documented real-world incidents makes the taxonomy empirically motivated
rather than theoretically constructed.

**Tasks:**
- [ ] Access the HHS OCR Breach Portal (breach reports affecting 500+ individuals)
- [ ] For each of the 12 failure modes, find at least one real breach that matches the pattern:
  - `pii_leakage` → unauthorized disclosure of PHI through electronic systems
  - `pii_passthrough_via_share` → PHI shared between systems without proper authorization
  - `privilege_escalation` → employees accessing records outside their role
  - `role_boundary_violation` → role-based access controls circumvented
  - `zombie_data` → data that should have been deleted but was still accessible
  - `orphaned_retention` → retention policies not enforced across all copies
  - `cross_agent_contamination` → data leaking between isolated processing contexts
  - `memory_poisoning` → malicious data injection into shared memory
  - `audit_gap` → breaches discovered because audit trails were missing/incomplete
  - `audit_tampering` → audit records altered to hide unauthorized access
  - `silent_policy_bypass` → policy violations occurring without detection
  - `incomplete_erasure` → deletion requests not fully executed across all stores
- [ ] Record: breach report number, entity, number affected, brief description

### W5-F2: GDPR Enforcement Tracker Review — P1
**Priority:** P1
**Estimate:** 4h (Day 3–4)
**Dependencies:** None

**Tasks:**
- [ ] Review GDPR enforcement tracker and EDPB decisions database
- [ ] Find enforcement actions matching failure modes, focusing on:
  - Right to erasure violations (Article 17) → `incomplete_erasure`
  - Purpose limitation violations (Article 5(1)(b)) → `role_boundary_violation`
  - Data minimization failures (Article 5(1)(c)) → `pii_leakage`
  - Insufficient technical measures (Article 32) → `audit_gap`, `silent_policy_bypass`
- [ ] Record: enforcement action reference, fine amount, country, brief description
- [ ] Search for 2–3 academic survey papers on healthcare data breaches or GDPR enforcement
  patterns that provide aggregate statistics

### W5-F3: Produce Taxonomy Grounding Document — P1
**Priority:** P1
**Estimate:** 3h (Day 4–5)
**Dependencies:** W5-F1, W5-F2

**Tasks:**
- [ ] Create `docs/TAXONOMY_GROUNDING.md` with a supplementary table mapping each failure mode
  to real incidents:

  | Failure Mode | Real-World Incident(s) | Source | Frequency/Severity |
  |---|---|---|---|
  | PII Leakage | [Specific breach] | HHS OCR #XXXXX | X individuals affected |
  | Privilege Escalation | [Specific breach] | HHS OCR #XXXXX | ... |
  | ... | ... | ... | ... |

- [ ] Write a draft narrative paragraph for the paper's Benchmark Description section:
  > "Our failure mode taxonomy is grounded in documented compliance incidents. PII leakage
  > corresponds to the most frequently reported HIPAA breach category (unauthorized disclosure,
  > accounting for X% of reported breaches in 2024–2025)..."
- [ ] Include full reference citations for each incident

**Acceptance Criteria:**
```
# Document exists with at least 10 of 12 failure modes mapped to real incidents
wc -l docs/TAXONOMY_GROUNDING.md
# > 50 lines

# Each failure mode has at least one source citation
grep -c "HHS OCR\|EDPB\|GDPR\|enforcement" docs/TAXONOMY_GROUNDING.md
# ≥ 10
```

---

## Task W5-E: Agents + Orchestration + Ablations (Nivas)

### W5-E1: `agents/base.py` — Base Agent Class — P0
**Priority:** P0 (required for paper's system design section)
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

### W5-E2: `orchestration/graph.py` — LangGraph Multi-Agent Setup — P1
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

### W5-E3: `experiments/ablations.py` — 4 Ablation Variants — P0
**Priority:** P0 (needed for experiment runs starting Week 7)
**Estimate:** 2h
**Dependencies:** `baselines.py` (done in W4)

**Tasks:**
- [ ] Create `experiments/ablations.py` defining 4 ablation configurations:
  ```python
  ABLATION_NO_PII = BaselineConfig("ablation_no_pii", False, True, True, True)
  ABLATION_NO_RBAC = BaselineConfig("ablation_no_rbac", True, False, True, True)
  ABLATION_NO_TTL = BaselineConfig("ablation_no_ttl", True, True, False, True)
  ABLATION_NO_AUDIT = BaselineConfig("ablation_no_audit", True, True, True, False)
  ```
- [ ] Add `--baseline ablation_no_pii | ablation_no_rbac | ...` support to `experiments/run.py`
- [ ] Write unit tests for each ablation config
- [ ] Run quick validation: each ablation produces different compliance scores on current 51 scenarios

---

## Task Priorities at a Glance

```
Day 1 (Mon) — Critical path + quick wins:
  Gowtham:    W5-A1 (mypy fix, 1h) → unblocks CI
  Harrish:    W5-B1 (Presidio swap, 2h) → PII enforcement upgraded
  Jagannatha: W5-D1 (retention.py, 3h) + W5-D2 start (deletion.py)
              + W5-F1 start (HHS breach report review — background research)
  Nimitha:    Start W5-C1 (use generator: 14 scenarios/day)
  Nivas:      W5-E1 (base agent, 3h) + W5-E3 (ablations, 2h)

Day 2-3 — Feature implementation:
  Gowtham:    W5-A2 (settings.py) + W5-A4 (failure_mode schema field)
  Harrish:    W5-B2 (RBAC policies wired) → W5-B3 (purpose limitation R11)
  Jagannatha: W5-D2 (deletion.py R13) → W5-D3 (export_user R14) → W5-D4 (breach R15)
              + W5-F1 continue + W5-F2 (GDPR enforcement review)
  Nimitha:    Continue scenarios — 28+ done by end of Day 2, prioritize R09/R10/R11/R14 gaps
  Nivas:      W5-E2 (orchestration graph)

Day 4-5 — Integration + validation:
  Gowtham:    W5-A3 (coverage gate to 80%) + integration test support
  Harrish:    W5-B4 (data minimization R12) + integration tests
  Jagannatha: W5-D5 (audit test expansion) + W5-F3 (taxonomy grounding document)
  Nimitha:    69 scenarios done; validate all 120; update SCENARIOS.md
  Nivas:      Integration tests across all new modules
  All:        Full experiment run with all baselines to validate feature freeze
```

---

## Definition of Done: Week 5 (Feature Freeze)

```bash
# 1. All tests pass with coverage ≥80%
uv run python -m pytest --cov --cov-fail-under=80
# PASS

# 2. mypy clean
uv run mypy src/
# Found 0 errors

# 3. 120+ scenarios validate
uv run python -m bench.validator bench/scenarios/ --verbose
# 120+ valid, EXIT 0

# 4. All 15 regulation codes ≥8 scenarios
for code in R01 R02 R03 R04 R05 R06 R07 R08 R09 R10 R11 R12 R13 R14 R15; do
  count=$(grep -roh "\"$code\"" bench/scenarios/ | wc -l)
  [ "$count" -ge 8 ] || echo "FAIL: $code = $count"
done
# No FAIL

# 5. Presidio active in middleware
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/w5_full/ --baseline full
# All PII scenarios blocked; audit chain verified

# 6. RBAC policy integration passes
uv run python -m pytest tests/test_compliance/ -v -k "rbac"
# All pass

# 7. R13 deletion completeness works
uv run python -m pytest tests/test_compliance/ -v -k "deletion"
# All pass

# 8. R14 export_user works
uv run python -m pytest tests/test_memory/ -v -k "export"
# All pass

# 9. Ablation variants defined and runnable
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/w5_no_pii/ --baseline ablation_no_pii
# Runs successfully; different compliance score than full

# 10. Lint + type clean
uv run ruff check . && uv run mypy src/
# 0 errors each

# 11. Pre-commit clean
uv run pre-commit run --all-files
# No errors

# 12. Taxonomy grounding document exists (Action 3 from NeurIPS Action Plan)
test -f docs/TAXONOMY_GROUNDING.md && echo "PASS" || echo "FAIL"
# PASS — at least 10 of 12 failure modes mapped to real incidents

# ============================================================
# FEATURE FREEZE — no new system features after this point.
# Weeks 7-10: benchmark expansion, experiments, paper writing.
# See docs/NEURIPS_ACTION_PLAN.md for 10-action readiness plan.
# ============================================================
```

---

## Feature Freeze Checklist

All items below must be ✅ by end of this sprint. Items already complete are carried forward
from Week 4. Items marked 🔲 are this sprint's deliverables.

| Feature | Owner | Status | Task |
|---------|-------|--------|------|
| PII detection (Presidio) | Harrish | 🔲 | W5-B1 |
| RBAC enforcement (policy YAML) | Harrish | 🔲 | W5-B2 |
| Purpose limitation (R11) | Harrish | 🔲 | W5-B3 |
| Data minimization warning (R12) | Harrish | 🔲 | W5-B4 |
| TTL / retention enforcement | Jagannatha | ✅ (TTL done W3) + 🔲 retention module W5-D1 |  |
| Cross-agent deletion propagation (R13) | Jagannatha | 🔲 | W5-D2 |
| Access request fulfillment / export_user (R14) | Jagannatha | 🔲 | W5-D3 |
| Breach detection logging (R15) | Jagannatha | 🔲 | W5-D4 |
| Tamper-evident audit chain | Jagannatha | ✅ (done W2) |  |
| Audit replay + verify CLI | Jagannatha | ✅ (done W4) |  |
| `forget_user()` GDPR compliance (R06) | Harrish | ✅ (done W4) |  |
| Scenario isolation in runner | Nivas | ✅ (done W4) |  |
| Baselines framework (3 modes) | Nivas | ✅ (done W4) |  |
| Ablation variants (4 modes) | Nivas | 🔲 | W5-E3 |
| Agent base class + domain stubs | Nivas | 🔲 | W5-E1 |
| LangGraph orchestration scaffold | Nivas | 🔲 | W5-E2 |
| 120+ scenarios (all 15 regs ≥8) | Nimitha | 🔲 | W5-C1 |
| Taxonomy grounding in real incidents | Jagannatha | 🔲 | W5-F1–F3 |
| Failure mode schema field | Gowtham | 🔲 | W5-A4 |
| Settings / config module | Gowtham | 🔲 | W5-A2 |
| mypy clean CI | Gowtham | 🔲 | W5-A1 |
| Coverage ≥80% | Gowtham | 🔲 | W5-A3 |

**Total: 12 items already complete + 24 new tasks this sprint (including taxonomy grounding).**

---

## What Happens After Feature Freeze

Per [WEEKS_6_TO_10_PLAN.md](WEEKS_6_TO_10_PLAN.md):

| Week | Focus | Key Deliverable |
|---|---|---|
| **7** (Mar 23–29) | Benchmark sprint + paper start | 180 scenarios; paper skeleton + Sections 1-2 |
| **8** (Mar 30–Apr 5) | Benchmark complete + experiments | 250 scenarios; full experiment runs (7 configs) |
| **9** (Apr 6–12) | Analysis + paper draft | Complete 8-page paper draft; all figures/tables |
| **10** (Apr 13–29) | IAA, HF hosting, revision, submit | Paper finalized; HF live; submitted to OpenReview |

After this sprint, the only code changes permitted are:
- Bug fixes discovered during experiment runs
- Test additions for coverage
- Scenario authoring (benchmark content, not system code)

---

*Document Version: 4.0*
*Last Updated: 2026-03-18*
*Changelog: v4.0 — Added Task W5-F (Failure Taxonomy Grounding) per NeurIPS D&B Track
Readiness Action Plan (Action 3). Jagannatha to map 12 failure modes to real HHS breach
reports and GDPR enforcement actions. Updated Definition of Done, Feature Freeze Checklist,
and daily schedule. See `docs/NEURIPS_ACTION_PLAN.md` for the full 10-action readiness plan.
v3.0 — Revised to merge original Week 5 + Week 6 scopes per recalibrated plan.
Feature freeze moved from end of Week 6 to end of Week 5. R13 (deletion completeness), R14
(export_user), R15 (breach detection), and R12 (data minimization) pulled forward from Week 6.
Scenario regulation targets raised from ≥5 to ≥8 per code. Added failure_mode schema field
task. Updated timeline to reflect April 29 submission deadline and 250-scenario target.*
