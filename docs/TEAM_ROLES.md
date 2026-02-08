# ComplianceMAS: Team Roles & Ownership Plan

## Overview

This document defines the 5-student role assignments and ownership areas across the full 16-week ComplianceMAS project timeline. Each student owns specific components end-to-end — from implementation through testing to paper writing.

---

## Role Summary

| Role | Focus Area | Owned Components |
|------|-----------|------------------|
| **Gowtham Siddegowda** | Infrastructure & DevOps | Repo, CI/CD, Python env, config, release packaging, regulatory mapping validation | 
| **Mohamadh Harrish Abdul Ajees** | Memory System | Memory API, private/shared stores, TTL, compliance middleware |
| **Nimitha Siddaraju** | Benchmark & Scenarios | Scenario schema, validator, generator, all 200 scenarios |
| **Jagannatha Shah Arsid** | Audit & Compliance | Audit logger, hash chain, PII detection, RBAC, retention policies |
| **Nivas Annamareddy** | DB, CLI, Orchestration & Analysis | SQLite, CLI runner, agents, LangGraph orchestration, experiment analysis |
| **Rahul Gupta** | Oversight | Architecture review, paper writing |

---

## Component Ownership Map

```
src/compliancemas/
├── cli.py                    [A]  Main CLI entrypoint
├── memory/                   [B]  Memory system
│   ├── models.py             [B]  Pydantic models
│   ├── api.py                [B]  High-level API facade
│   ├── private.py            [B]  Private memory store
│   ├── shared.py             [B]  Shared memory store
│   └── ttl.py                [B]  TTL enforcement
├── compliance/               [D]  Compliance middleware
│   ├── middleware.py          [D]  Main orchestrator
│   ├── pii.py                [D]  PII scanner (regex → Presidio)
│   ├── rbac.py               [D]  Role-based access control
│   ├── retention.py           [D]  TTL policy enforcement
│   └── deletion.py            [D]  Cross-agent deletion propagation
├── audit/                    [D]  Audit logging
│   ├── models.py             [D]  Audit entry schema
│   ├── logger.py             [D]  JSONL + hash chain writer
│   ├── replay.py             [D]  Audit reconstruction
│   └── verify.py             [D]  Hash chain verification
├── agents/                   [E]  Agent implementations
│   ├── base.py               [E]  Base agent class
│   ├── healthcare.py          [E]  Healthcare domain agents
│   ├── financial.py           [E]  Financial domain agents
│   ├── legal.py               [E]  Legal domain agents
│   └── hr.py                  [E]  HR domain agents
├── orchestration/            [E]  Multi-agent coordination
│   ├── graph.py              [E]  LangGraph setup
│   ├── coordinator.py         [E]  Coordination logic
│   └── isolation.py           [E]  Memory isolation enforcement
├── db/                       [E]  Database layer
│   ├── schema.py             [E]  Table definitions
│   └── connection.py          [E]  Connection management
└── config/                   [A]  Configuration
    ├── settings.py           [A]  Global settings
    └── policies/             [D]  RBAC policy files
        ├── healthcare.yml    [D]
        ├── financial.yml      [D]
        ├── legal.yml          [D]
        └── hr.yml             [D]

bench/                        [C]  Benchmark
├── schema.py                 [C]  Scenario Pydantic schema
├── validator.py              [C]  Scenario validation
├── generator.py              [C]  Scenario generation helpers
├── loader.py                 [C]  Load scenarios from files
└── scenarios/                [C]  200 scenario files
    ├── healthcare/           [C]  60 scenarios
    ├── financial/            [C]  50 scenarios
    ├── legal/                [C]  40 scenarios
    ├── hr/                   [C]  30 scenarios
    └── cross_domain/         [C]  20 scenarios

experiments/                  [E]  Experiment running
├── run.py                    [E]  Main CLI runner
├── baselines.py              [E]  Baseline configurations
├── ablations.py              [E]  Ablation configurations
└── analyze.py                [E]  Results analysis

tests/                             Test suite
├── conftest.py               [A]  Shared fixtures
├── test_memory/              [B]  Memory tests
├── test_compliance/          [D]  Compliance tests
├── test_audit/               [D]  Audit tests
└── test_integration/         [E]  End-to-end tests

scripts/                           Utility scripts
├── setup_ollama.sh           [A]  Local model setup
├── run_experiments.sh        [E]  Experiment batch runner
└── generate_scenarios.py     [C]  Scenario generation

.github/workflows/            [A]  CI/CD pipelines
```

---

## Phase-by-Phase Ownership

### Phase 1: Foundation (Weeks 1-2)

**Goal:** Repository with Memory API, Audit Logger, and 10 scenarios running end-to-end.

| Student | Deliverables | Tasks |
|---------|-------------|-------|
| **Gowtham Siddegowda** | Repo, Python env, CI pipeline | A1: Repo setup, A2: pyproject.toml + uv, A3: GitHub Actions CI (lint, test, validate) |
| **Mohamadh Harrish Abdul Ajees** | Memory API complete | B1: Memory models (MemoryRecord, MemoryQuery, ShareRequest, DeleteRequest), B2: Private memory store, B3: Shared memory store, B4: Memory API facade |
| **Nimitha Siddaraju** | Benchmark foundation | C1: Scenario schema (Category, Domain, Agent, MemoryOperation, ExpectedOutcome, Scenario), C2: Scenario validator CLI, C3: First 5 scenarios (s001-s005) |
| **Jagannatha Shah Arsid** | Audit system + PII scanning | D1: Audit entry model, D2: Audit logger with hash chain (JSONL + SHA256), D3: PII scanner with regex (SSN, email, phone, MRN) |
| **Nivas Annamareddy** | DB + CLI + scenarios | A4: SQLite schema (private_memory, shared_memory, user_memory_map), A5: CLI runner skeleton (Typer), D4: Second 5 scenarios (s006-s010), I1: End-to-end wiring |

---

### Phase 2: Core Hardening (Weeks 3-4)

**Goal:** Share/delete operations, TTL enforcement, and audit replay working reliably.

| Student | Deliverables | Tasks |
|---------|-------------|-------|
| **Gowtham Siddegowda** | CI hardening | Coverage gates (>80%), scenario validation in CI, pre-commit hook setup, `conftest.py` shared fixtures |
| **Mohamadh Harrish Abdul Ajees** | Memory hardening | Share/delete propagation across stores, TTL enforcement on reads (`memory/ttl.py`), memory API error handling, edge-case tests |
| **Nimitha Siddaraju** | Scenario expansion | 20+ additional scenarios across all domains, `bench/generator.py` helper templates, improve validator with cross-reference checks |
| **Jagannatha Shah Arsid** | Audit replay + PII hardening | `audit/replay.py` reconstruction from JSONL, `audit/verify.py` CLI tool, PII scanner false-positive reduction, unit tests for all compliance paths |
| **Nivas Annamareddy** | Experiment framework | `experiments/baselines.py` (none/rbac/full configs), CLI runner improvements (progress bars, error recovery), SQLite query optimization, results writer (audit.jsonl, results.json, summary.csv) |

---

### Phase 3: Compliance Complete (Weeks 5-6) — FEATURE FREEZE

**Goal:** Presidio PII, RBAC policy engine, forget propagation all working. No new features after Week 6.

| Student | Deliverables | Tasks |
|---------|-------------|-------|
| **Gowtham Siddegowda** | Config management + docs | `config/settings.py` (global settings with pydantic-settings), documentation cleanup, CI for compliance test suite |
| **Mohamadh Harrish Abdul Ajees** | Compliance middleware integration | Wire compliance middleware into Memory API, `forget_user()` propagation across all stores, purpose limitation enforcement, data minimization warnings |
| **Nimitha Siddaraju** | Scenario coverage | Scenarios covering all 5 compliance categories (C1-C5), scenarios for all 15 regulatory requirements (R01-R15), ground truth annotations refined |
| **Jagannatha Shah Arsid** | Full compliance engine | Presidio upgrade (`compliance/pii.py`), RBAC YAML policy engine (`compliance/rbac.py` + `config/policies/*.yml`), retention enforcement (`compliance/retention.py`), cross-agent deletion (`compliance/deletion.py`) |
| **Nivas Annamareddy** | Agent + orchestration foundation | `agents/base.py` (base agent class), domain agent stubs (healthcare, financial, legal, HR), `orchestration/graph.py` LangGraph setup, `orchestration/coordinator.py` |

---

### Phase 4: Multi-Agent Coordination (Weeks 7-8)

**Goal:** Agent isolation, controlled sharing, and contamination prevention verified.

| Student | Deliverables | Tasks |
|---------|-------------|-------|
| **Gowtham Siddegowda** | Multi-agent CI + monitoring | CI for multi-agent integration tests, test timing/performance tracking, observability logging |
| **Mohamadh Harrish Abdul Ajees** | Memory isolation | Cross-agent memory barriers, controlled sharing protocols, memory isolation enforcement in API, stress tests for concurrent access |
| **Nimitha Siddaraju** | Advanced scenarios | Cross-agent contamination scenarios, error propagation scenarios, conflicting memory scenarios, poisoning attack scenarios |
| **Jagannatha Shah Arsid** | Cross-agent compliance | Contamination detection rules, cross-agent audit trail correlation, breach detection logging (R15), compliance regression test suite |
| **Nivas Annamareddy** | Orchestration complete | `orchestration/isolation.py` enforcement, multi-agent test harness, domain agents complete (healthcare/financial/legal/HR), coordinator handoff logic |

---

### Phase 5: Benchmark Complete (Weeks 9-10)

**Goal:** 200 scenarios with validators and ground truth, all passing.

| Student | Deliverables | Tasks |
|---------|-------------|-------|
| **Gowtham Siddegowda** | CI for full benchmark | Automated full-suite validation in CI, benchmark run time tracking, release-candidate packaging |
| **Mohamadh Harrish Abdul Ajees** | Memory system polish | Edge case fixes found during benchmark runs, API documentation, performance profiling of memory ops |
| **Nimitha Siddaraju** | 200 scenarios complete | All scenario files written and validated (healthcare: 60, financial: 50, legal: 40, HR: 30, cross-domain: 20), scenario documentation (`docs/SCENARIOS.md`), domain distribution analysis |
| **Jagannatha Shah Arsid** | Compliance coverage | Policy files for all 4 domains, compliance coverage matrix (scenario × regulation), per-regulation test validation |
| **Nivas Annamareddy** | Benchmark infrastructure | `bench/loader.py` optimization, batch scenario runner, results aggregation across 200 scenarios, summary statistics generation |

---

### Phase 6: Experiments (Weeks 11-12)

**Goal:** Full experiment runs with local models + paid API subset (80-120 scenarios).

| Student | Deliverables | Tasks |
|---------|-------------|-------|
| **Gowtham Siddegowda** | Experiment infrastructure | Batch runner scripts, Colab setup (optional), cost monitoring, caching verification |
| **Mohamadh Harrish Abdul Ajees** | Memory performance data | Latency overhead measurement (<50ms target), token overhead measurement (<10% target), memory operation profiling |
| **Nimitha Siddaraju** | Experiment design | Scenario sampling strategy for paid API subset, result validation against ground truth, baseline comparison data |
| **Jagannatha Shah Arsid** | Compliance scoring | Compliance score computation pipeline, PII leak rate analysis, access violation rate analysis, retention/deletion completeness metrics |
| **Nivas Annamareddy** | Experiment execution | `experiments/ablations.py` (4 ablation variants), full local-model runs (all 200 scenarios × 3 baselines), paid API runs (80-120 scenario subset), `experiments/analyze.py` results pipeline |

---

### Phase 7: Analysis & Paper (Weeks 13-16)

**Goal:** Error taxonomy, ablation analysis, paper draft submitted to NeurIPS 2026.

| Student | Deliverables | Tasks |
|---------|-------------|-------|
| **Gowtham Siddegowda** | Release & reproduction | Open-source release packaging, reproduction scripts, README with full instructions, CI badges and build status |
| **Mohamadh Harrish Abdul Ajees** | Paper: System section | Memory system architecture description, Memory API documentation, system comparison table (vs. MAGPIE, Collaborative Memory) |
| **Nimitha Siddaraju** | Paper: Benchmark section | Benchmark design methodology, scenario statistics and distribution, domain coverage analysis, scenario examples for paper |
| **Jagannatha Shah Arsid** | Paper: Compliance analysis | Error taxonomy by category, per-regulation breakdown (R01-R15 scores), compliance score tables, failure mode analysis |
| **Nivas Annamareddy** | Paper: Experiments section | Results visualization (matplotlib/seaborn), ablation charts and tables, baseline comparison figures, experiment methodology writeup |

**Shared (All Students + Advisor):**
- Paper abstract, introduction, conclusion
- Related work positioning
- Response to internal review feedback
- Final proofreading

---

## Workload Estimate by Phase

| Phase | Gowtham Siddegowda | Mohamadh Harrish Abdul Ajees | Nimitha Siddaraju | Jagannatha Shah Arsid | Nivas Annamareddy |
|-------|---|---|---|---|---|
| Wk 1-2: Foundation | 7h | 12h | 9h | 8h | 11h |
| Wk 3-4: Core Hardening | 6h | 10h | 8h | 10h | 10h |
| Wk 5-6: Compliance Complete | 6h | 10h | 10h | 12h | 12h |
| Wk 7-8: Multi-Agent | 5h | 10h | 10h | 10h | 12h |
| Wk 9-10: Benchmark Complete | 5h | 6h | 14h | 8h | 10h |
| Wk 11-12: Experiments | 6h | 6h | 8h | 10h | 12h |
| Wk 13-16: Analysis & Paper | 8h | 8h | 8h | 10h | 10h |
| **Total** | **43h** | **62h** | **67h** | **68h** | **77h** |

> Note: Estimates are per-phase, not per-week. Student E has the highest total because they own the critical integration path (DB → CLI → orchestration → experiments → analysis). Advisor time is not included.

---

## Dependency Chain

```
Phase 1 (Weeks 1-2)
  A: Repo → Env → CI
  E: SQLite ──────────────────────────┐
  B: Models → Private → Shared → API  │
  C: Schema → Validator → Scenarios   │
  D: Audit Model → Logger → PII       │
  E: CLI Runner ◄─────────────────────┘
       └── I1: End-to-End Wiring ◄── B:API, C:Validator, D:Logger

Phase 2 (Weeks 3-4)
  B: Share/Delete propagation, TTL ──┐
  D: Audit replay, verification      │
  E: Baselines, runner improvements ◄┘
  C: +20 scenarios
  A: CI gates, fixtures

Phase 3 (Weeks 5-6) ── FEATURE FREEZE ──
  D: Presidio, RBAC YAML, retention, deletion ─-─┐
  B: Middleware integration, forget_user()       │
  E: Agents, orchestration/graph ◄───────────────┘
  C: Full R01-R15 scenario coverage
  A: Config management

Phase 4 (Weeks 7-8)
  E: Orchestration complete, isolation ──┐
  B: Memory isolation barriers           │
  D: Cross-agent compliance ◄────────────┘
  C: Contamination/poisoning scenarios
  A: Multi-agent CI

Phase 5 (Weeks 9-10)
  C: 200 scenarios ────-──────┐
  E: Benchmark infrastructure │
  D: Coverage matrix ◄────────┘
  B: Polish, docs
  A: Release-candidate CI

Phase 6 (Weeks 11-12)
  E: Full experiment runs ─────-─┐
  D: Compliance scoring          │
  B: Performance measurement     │
  C: Result validation ◄─────────┘
  A: Batch infrastructure

Phase 7 (Weeks 13-16)
  ALL: Paper sections (parallel)
  E: Visualizations
  A: Release packaging
```

---

## Cross-Cutting Responsibilities

| Responsibility | Primary | Secondary |
|---------------|---------|-----------|
| Code review | All students review each other's PRs | Advisor reviews architecture |
| Testing | Each student tests their own components | E owns integration tests |
| Documentation | Each student documents their components | A owns repo-level docs |
| Bug triage | Owner of affected component | E helps with integration bugs |
| Performance | B (memory), E (experiments) | A (CI benchmarks) |
| Paper writing | D (compliance), E (experiments) | C (benchmark), B (system), A (reproduction) |
| Regulatory mapping | D (primary), Advisor (validation) | C (scenario alignment) |

---

## Advisor Responsibilities

The Faculty Advisor provides oversight across all phases:

| Phase | Advisor Role |
|-------|-------------|
| Weeks 1-2 | Architecture review, approve tech stack decisions |
| Weeks 3-6 | Review compliance middleware design, validate regulatory mappings (R01-R15) |
| Weeks 7-10 | Review multi-agent coordination design, benchmark methodology review |
| Weeks 11-12 | Experiment design review, statistical methodology guidance |
| Weeks 13-16 | Paper structure review, related work positioning, submission preparation |

---

*Document Version: 1.0*
*Last Updated: 2026-02-08*
