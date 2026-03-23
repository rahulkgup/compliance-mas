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

**Goal:** Presidio PII, RBAC policy engine, forget propagation all working. No new features after Week 6. Failure taxonomy grounded in real incidents.

| Student | Deliverables | Tasks |
|---------|-------------|-------|
| **Gowtham Siddegowda** | Config management + docs | `config/settings.py` (global settings with pydantic-settings), documentation cleanup, CI for compliance test suite |
| **Mohamadh Harrish Abdul Ajees** | Compliance middleware integration | Wire compliance middleware into Memory API, `forget_user()` propagation across all stores, purpose limitation enforcement, data minimization warnings |
| **Nimitha Siddaraju** | Scenario coverage | Scenarios covering all 5 compliance categories (C1-C5), scenarios for all 15 regulatory requirements (R01-R15), ground truth annotations refined |
| **Jagannatha Shah Arsid** | Full compliance engine + **taxonomy grounding (Action 3)** | Presidio upgrade, RBAC YAML policy engine, retention enforcement, cross-agent deletion, **`docs/TAXONOMY_GROUNDING.md`** — map 12 failure modes to real HHS/GDPR incidents |
| **Nivas Annamareddy** | Agent + orchestration foundation | `agents/base.py` (base agent class), domain agent stubs (healthcare, financial, legal, HR), `orchestration/graph.py` LangGraph setup, `orchestration/coordinator.py` |

---

### Phase 4: Benchmark Sprint + Paper Start + Adapter Dev (Weeks 7-8)

> **Updated per NeurIPS Action Plan.** Phase 4 now includes paper drafting (Action 5), external
> system adapter development (Action 2), regulatory context writing (Action 7), Ollama setup
> (Action 9), and compliance officer outreach (Action 6) alongside scenario expansion.

**Goal:** 250 scenarios complete. Paper Sections 2–5 drafted. Letta adapter running against benchmark. Ollama full-run started. Compliance officer outreach initiated.

| Student | Deliverables | Tasks |
|---------|-------------|-------|
| **Gowtham Siddegowda** | Paper LaTeX + figures + CI | NeurIPS LaTeX template setup, architecture diagram, multi-agent integration test CI, figure generation infrastructure |
| **Mohamadh Harrish Abdul Ajees** | Related Work + Regulatory Background + memory isolation | **Draft Related Work section (qualitative positioning table)**, **draft Regulatory Background subsection (Action 7)** — HIPAA/GDPR primer for ML reviewers, cross-agent memory barriers, stress tests |
| **Nimitha Siddaraju** | 250 scenarios + Benchmark section draft | Scenario sprint (120→250), cross-agent contamination and poisoning scenarios, **co-draft Benchmark Description section (Action 5)**, compliance officer review prep (Action 6) |
| **Jagannatha Shah Arsid** | System section draft + cross-agent compliance | **Co-draft System Description section (Action 5)**, contamination detection rules, cross-agent audit trail correlation, compliance regression tests |
| **Nivas Annamareddy** | **Letta adapter (Action 2)** + experiments + Methodology draft | **`experiments/adapters/letta_adapter.py`** — implement MemoryAPI interface against Letta SDK, run against full benchmark, ablation dry run, **draft Methodology section (Action 5)**, **begin Ollama full-run (Action 9)** |
| **Rahul Gupta** | **Paper outline (Action 1)** + outreach (Action 6) | **Revised paper outline using empirical-findings-first structure**, co-draft Related Work + Benchmark sections, **compliance officer outreach — review guide, spreadsheet, contact practitioners** |

---

### Phase 5: Analysis + Paper Draft (Weeks 9-10)

> **Updated per NeurIPS Action Plan.** Phase 5 now includes IAA study (Action 10), empirical
> comparison table (Action 4), LLM-mode analysis (Action 9), compliance officer feedback
> (Action 6), HF hosting with Croissant-RAI (Action 8), and paper completion.

**Goal:** Complete paper draft. All experiments finalized (internal + external + LLM-mode). IAA study complete. HF hosting live with Croissant-RAI metadata. Compliance officer feedback incorporated.

| Student | Deliverables | Tasks |
|---------|-------------|-------|
| **Gowtham Siddegowda** | HF hosting + **Croissant-RAI (Action 8)** + submission pkg | **Populate Croissant-RAI extension fields** (data provenance, sensitive content, bias, intended use), HF dataset upload, Gradio leaderboard, reproducibility checklist, submission package |
| **Mohamadh Harrish Abdul Ajees** | R01-R15 appendix + review | Full regulation mapping table with legal citations, internal paper review, **IAA tie-breaking (third annotator)** |
| **Nimitha Siddaraju** | **IAA annotator 1 (Action 10)** + appendices | Per-operation labeling of 50 scenarios (~300 decisions), Datasheets for Datasets appendix, scenario examples, **revise scenarios per compliance officer feedback (Action 6)** |
| **Jagannatha Shah Arsid** | **IAA annotator 2 (Action 10)** + appendices | Per-operation labeling of 50 scenarios (~300 decisions), **incident mapping appendix (Action 3)**, audit system documentation |
| **Nivas Annamareddy** | **Empirical comparison table (Action 4)** + LLM analysis | **Build empirical results table** from all experiment data (internal + Letta + ablations), **LLM-mode comparison analysis (Action 9)**, results visualization, re-run experiments if scenarios changed |
| **Rahul Gupta** | Paper completion + submission | Sections 5–8 (Experiments, Analysis, Ablation, Discussion), Abstract + Introduction (**empirical framing — Action 1**), **compliance officer feedback integration (Action 6)**, advisor review, submission to OpenReview |

---

### Phase 6–7: Combined into Phases 4–5 Above

> **Note:** The recalibrated timeline compresses the original 16-week plan into 10 weeks
> (ending April 29). Phases 6 (Experiments) and 7 (Analysis & Paper) are now absorbed into
> Phases 4 and 5 above. The original Phase 6 experiment work (full model runs, ablations,
> scoring pipelines) is distributed across Week 8–9 tasks. The original Phase 7 paper work
> is distributed across Week 7–10 tasks, starting much earlier per Action 5.
>
> See [WEEKS_6_TO_10_PLAN.md](WEEKS_6_TO_10_PLAN.md) for detailed weekly task breakdowns and
> [NEURIPS_ACTION_PLAN.md](NEURIPS_ACTION_PLAN.md) for the 10-action readiness plan.

---

## Workload Estimate by Phase (Updated)

> **Note:** Phases 6–7 are now absorbed into Phases 4–5 per the recalibrated 10-week timeline.
> New tasks from the NeurIPS Action Plan are shown in the last column.

| Phase | Gowtham | Harrish | Nimitha | Jagannatha | Nivas | New Action Plan Tasks |
|-------|---------|---------|---------|------------|-------|--------------------|
| Wk 1-2: Foundation | 7h | 12h | 9h | 8h | 11h | — |
| Wk 3-4: Core Hardening | 6h | 10h | 8h | 10h | 10h | — |
| Wk 5-6: Compliance Complete | 6h | 10h | 10h | 12h → **20h** | 12h | +8h Jagannatha (Action 3: taxonomy) |
| Wk 7-8: Benchmark + Paper + Adapter | 8h | **14h** | **18h** | **14h** | **22h** | +8h Harrish (Actions 5,7: paper sections), +14h Nivas (Action 2: Letta adapter + Action 9: Ollama) |
| Wk 9-10: Analysis + Paper + Submit | **16h** | 10h | **16h** | **14h** | **18h** | +6h Gowtham (Action 8: Croissant-RAI), +6h Nimitha (Action 10: IAA), +6h Jagannatha (Action 10: IAA) |
| **Total** | **43h** | **56h** | **61h** | **68h** | **73h** | |

> Nivas's total is highest due to the critical path: adapter development (Action 2) +
> experiment execution (Actions 4, 9) + results analysis. Jagannatha's increase comes from
> taxonomy grounding (Action 3) and IAA study (Action 10). Advisor (Rahul) time for Actions
> 1, 5, 6, 7 is not included in student totals.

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
| **External system evaluation** | **E (Nivas)** — adapter dev + runs | **D (Jagannatha)** — compliance scoring |
| **Domain expert outreach** | **Advisor (Rahul)** — network + coordination | **C (Nimitha)** — scenario prep + revision |
| **Croissant-RAI documentation** | **A (Gowtham)** — HF hosting + RAI fields | **Advisor** — content review |
| **IAA study** | **C (Nimitha)** + **D (Jagannatha)** — annotators | **B (Harrish)** — tie-breaker |
| **NeurIPS Action Plan tracking** | **Advisor (Rahul)** | All — weekly standup review |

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

*Document Version: 2.0*
*Last Updated: 2026-03-18*
*Changelog: v2.0 — Updated for NeurIPS D&B Track Readiness Action Plan integration. Phase 4
now includes paper drafting (Action 5), external system adapter (Action 2), regulatory context
(Action 7), Ollama runs (Action 9), and compliance officer outreach (Action 6). Phase 5 now
includes IAA study (Action 10), Croissant-RAI (Action 8), empirical comparison table (Action 4),
and paper completion. Phases 6–7 absorbed into Phases 4–5 per recalibrated timeline. Updated
cross-cutting responsibilities and workload estimates. See `docs/NEURIPS_ACTION_PLAN.md`.*
