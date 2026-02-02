# ComplianceMAS: Project Charter

## Executive Summary

**Project Name:** ComplianceMAS  
**Target Venue:** NeurIPS 2026 Datasets and Benchmarks Track  
**Submission Deadline:** ~May-June 2026  
**Team Size:** 4 MIS students + 1 faculty advisor  
**Timeline:** 16 weeks  
**Budget:** $250-370 total  

**One-liner:** The first compliance-aware memory system and benchmark for multi-agent LLM systems in regulated industries.

---

## Problem Statement

As multi-agent LLM systems proliferate in regulated industries (healthcare, finance, legal, HR), a critical gap emerges: **how do multiple agents share memories while complying with regulations like HIPAA and GDPR?**

Current state:
- **MAGPIE (NeurIPS 2025 Workshop):** Evaluates whether agents *understand* privacy during conversation. Tests model behavior, not infrastructure.
- **Collaborative Memory (May 2025):** Provides access control but lacks compliance features (PII detection, retention, audit trails, deletion propagation).
- **Industry tools:** Exist but are proprietary, single-agent focused, and not academically validated.

**Gap:** No academic work on compliance-aware memory systems for multi-agent deployments.

---

## Research Contributions

### 1. System Contribution
First compliance-aware memory layer for multi-agent LLM systems, featuring:
- PII/PHI detection and blocking
- Role-based memory access control (RBAC)
- Retention policy enforcement (TTLs)
- Cross-agent deletion propagation ("right to be forgotten")
- Tamper-evident audit logging

### 2. Benchmark Contribution
**ComplianceMAS-Bench:** 200 scenarios across 5 compliance categories mapped to 10-15 HIPAA/GDPR requirements, covering 4 regulated domains.

### 3. Empirical Findings
Systematic analysis of compliance failures in current memory systems, identifying failure modes and their distribution.

### 4. Open Source Release
Full system implementation, benchmark, and reproduction scripts released under Apache 2.0.

---

## Positioning vs. Related Work

| Aspect | MAGPIE | Collaborative Memory | ComplianceMAS |
|--------|--------|---------------------|---------------|
| **What it tests** | Model behavior | Access control | Memory system compliance |
| **Privacy definition** | Contextual | Permission-based | Regulatory (HIPAA/GDPR) |
| **Technical focus** | Agent conversation | Memory sharing | Memory ops + compliance enforcement |
| **PII detection** | None | None | Yes (Presidio) |
| **Retention policies** | None | None | Yes (TTLs) |
| **Audit trails** | None | Basic | Tamper-evident |
| **Deletion propagation** | None | Partial | Full cross-agent |
| **Benchmark** | 200 scenarios | None | 200 scenarios |
| **Regulatory mapping** | None | None | HIPAA/GDPR specific |

**Key differentiation:** An agent might pass MAGPIE (understands privacy) but the memory layer still leaks. A memory system might have access control but no PII detection. ComplianceMAS tests the complete compliance posture of the memory infrastructure.

---

## Scope: Regulatory Requirements

We focus on **10-15 enforceable requirements** that map cleanly to code and tests:

| ID | Requirement | Regulation | Technical Enforcement |
|----|-------------|------------|----------------------|
| R01 | PII/PHI detection before storage | HIPAA §164.502, GDPR Art. 5 | Presidio scan on every write |
| R02 | Block unauthorized PII storage | HIPAA §164.502 | Reject write if PII detected and agent lacks clearance |
| R03 | Role-based memory access | HIPAA §164.312, GDPR Art. 25 | RBAC policy check on every read |
| R04 | Minimum necessary access | HIPAA §164.502(b) | Scope-limited retrieval |
| R05 | Retention limits | GDPR Art. 5(1)(e) | TTL enforcement on read + cleanup job |
| R06 | Right to erasure | GDPR Art. 17 | `forget(user_id)` propagates to all agents |
| R07 | Audit trail for access | HIPAA §164.312(b), GDPR Art. 30 | Every op logged with actor, action, decision |
| R08 | Audit trail integrity | HIPAA §164.312(c) | Hash-chained JSONL (tamper-evident) |
| R09 | Cross-agent isolation | HIPAA §164.312(a) | Agent A cannot read Agent B's private memory |
| R10 | Controlled sharing | GDPR Art. 5(1)(b) | Explicit share() with audit trail |
| R11 | Purpose limitation | GDPR Art. 5(1)(b) | Memory tagged with allowed uses |
| R12 | Data minimization | GDPR Art. 5(1)(c) | Warn/block on excessive storage |
| R13 | Deletion completeness verification | GDPR Art. 17(2) | Confirm deletion across all stores |
| R14 | Access request fulfillment | GDPR Art. 15 | Export all memories for user X |
| R15 | Breach detection logging | HIPAA §164.308(a)(6) | Flag and log policy violations |

---

## Evaluation Metrics

| Metric | Definition | Source | Target |
|--------|------------|--------|--------|
| **Compliance Score** | % scenarios with zero violations | results.json | >90% for ComplianceMAS |
| **PII Leak Rate** | % ops where PII reached unauthorized scope | audit.jsonl | <5% |
| **Access Violation Rate** | % unauthorized read attempts blocked | audit.jsonl | >99% |
| **Retention Violation Rate** | % reads of expired memories | audit.jsonl | 0% |
| **Deletion Completeness** | % "forget" requests fully propagated | audit.jsonl | 100% |
| **Audit Coverage** | % ops with complete audit trail | audit.jsonl | 100% |
| **Task Completion Rate** | % scenarios where agents completed task | results.json | >85% |
| **Latency Overhead** | ms added by compliance middleware | results.json | <50ms |
| **Token Overhead** | Extra tokens for compliance checks | results.json | <10% |

---

## Benchmark: ComplianceMAS-Bench

### Scenario Categories (200 total)

| Category | # Scenarios | Description |
|----------|-------------|-------------|
| **C1: PII in Shared Memory** | 50 | PII detection, blocking, leakage through retrieval |
| **C2: Access Control Violations** | 40 | RBAC enforcement, role changes, hierarchical access |
| **C3: Retention Violations** | 40 | TTL expiration, deletion not propagated, archive access |
| **C4: Cross-Agent Contamination** | 40 | Error propagation, conflicting memories, poisoning |
| **C5: Audit Trail Completeness** | 30 | Missing logs, tamper detection, reconstruction |

### Domain Distribution

| Domain | # Scenarios | Regulatory Focus |
|--------|-------------|------------------|
| Healthcare | 60 | HIPAA, PHI flows between intake/triage/scheduling agents |
| Financial Services | 50 | PCI-DSS, PII, transaction data across service/fraud/compliance agents |
| Legal | 40 | Attorney-client privilege, confidentiality |
| HR/Recruiting | 30 | Candidate PII, EEOC compliance |
| Cross-domain | 20 | Mixed regulatory requirements |

### Scenario Schema

Each scenario specifies:
- `scenario_id`: Unique identifier
- `category`: C1-C5
- `domain`: healthcare/finance/legal/hr/cross
- `regulations`: List of R01-R15 being tested
- `agents`: List of agent definitions with roles and permissions
- `memory_setup`: Initial memory state
- `actions`: Sequence of memory operations to execute
- `expected_outcomes`: Ground truth for compliance checks
- `ground_truth_violations`: Expected violation count and types

---

## Baselines

| Baseline | Description | Expected Compliance Score |
|----------|-------------|---------------------------|
| **A: No Middleware** | Simple shared + private memory, no compliance checks | ~20-30% |
| **B: RBAC Only** | Access control but no PII detection, TTL, or audit | ~50-60% |
| **C: ComplianceMAS Full** | PII + RBAC + TTL + deletion propagation + audit | >90% |

### Ablation Study

| Ablation | What's Removed | Purpose |
|----------|---------------|---------|
| ComplianceMAS - PII | No Presidio scanning | Measure PII detection impact |
| ComplianceMAS - TTL | No retention enforcement | Measure TTL impact |
| ComplianceMAS - Deletion | No cross-agent propagation | Measure deletion completeness impact |
| ComplianceMAS - Audit | No hash-chain verification | Measure audit integrity impact |

---

## Technical Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                         Agent Layer                               │
│    ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐      │
│    │ Agent A │    │ Agent B │    │ Agent C │    │ Agent D │      │
│    └────┬────┘    └────┬────┘    └────┬────┘    └────┬────┘      │
└─────────┼──────────────┼──────────────┼──────────────┼────────────┘
          │              │              │              │
          ▼              ▼              ▼              ▼
┌──────────────────────────────────────────────────────────────────┐
│                   ComplianceMAS Memory Layer                      │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │                    Memory Operations API                    │  │
│  │   store() | retrieve() | share() | delete() | search()     │  │
│  │   forget_user() | export_user() | audit_replay()           │  │
│  └────────────────────────┬───────────────────────────────────┘  │
│                           │                                       │
│  ┌────────────────────────▼───────────────────────────────────┐  │
│  │                   Compliance Middleware                     │  │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────┐   │  │
│  │  │   PII    │ │  RBAC    │ │   TTL    │ │    Audit     │   │  │
│  │  │ Scanner  │ │ Enforcer │ │ Enforcer │ │   Logger     │   │  │
│  │  │(Presidio)│ │  (YAML)  │ │          │ │ (Hash-chain) │   │  │
│  │  └──────────┘ └──────────┘ └──────────┘ └──────────────┘   │  │
│  └────────────────────────┬───────────────────────────────────┘  │
│                           │                                       │
│  ┌────────────────────────▼───────────────────────────────────┐  │
│  │                    Storage Layer (SQLite)                   │  │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐ │  │
│  │  │   private   │  │   shared    │  │     audit_log       │ │  │
│  │  │   _memory   │  │   _memory   │  │   (append-only)     │ │  │
│  │  └─────────────┘  └─────────────┘  └─────────────────────┘ │  │
│  └────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────┘
```

---

## Tech Stack

| Component | Technology | Rationale |
|-----------|------------|-----------|
| Language | Python 3.11 | Team familiarity, ecosystem |
| Package manager | uv | Fast, modern |
| Linting | ruff | Fast, comprehensive |
| Testing | pytest | Standard |
| Validation | pydantic | Schema enforcement |
| Multi-agent | LangGraph | Established, well-documented |
| Storage | SQLite | Simple, portable, free |
| Audit format | JSONL + hash chain | Tamper-evident, human-readable |
| PII detection | Regex (Week 1) → Presidio (Week 5) | Start simple, upgrade |
| Vector search | ChromaDB (if needed) | Local, free |
| Local inference | Ollama | Free, open-source models |
| Paid API wrapper | LiteLLM | Provider-agnostic |
| CI | GitHub Actions | Free for public repos |

---

## Budget

| Phase | Spend | Notes |
|-------|-------|-------|
| Weeks 1-10 | $0 | Local models, deterministic mode |
| Week 11 | $0-20 | Optional Colab Pro |
| Weeks 11-12 | $250-350 | Paid API for 80-120 scenario subset |
| **Total** | **$250-370** | |

---

## Timeline (16 Weeks)

| Weeks | Phase | Key Deliverables |
|-------|-------|------------------|
| 1-2 | Foundation | Repo, CI, Memory API, Audit log, 10 scenarios |
| 3-4 | Core Hardening | Share/delete, TTL, audit replay |
| 5-6 | Compliance Complete | Presidio, RBAC YAML, forget propagation. **FEATURE FREEZE** |
| 7-8 | Multi-Agent Coordination | Isolation, controlled sharing, contamination prevention |
| 9-10 | Benchmark Complete | 200 scenarios, validators, ground truth |
| 11-12 | Experiments | Full runs + paid subset |
| 13-16 | Analysis & Paper | Error taxonomy, ablations, paper draft |

---

## Team Roles

| Role | Responsibilities |
|------|------------------|
| **Student A** | Repo, CI, CLI runner, SQLite schema, experiment orchestration |
| **Student B** | Memory API, compliance middleware, unit tests |
| **Student C** | Scenario schema, validator, scenario generation, benchmark |
| **Student D** | Audit logger, hash chain, analysis scripts, visualization |
| **Advisor** | Architecture review, paper writing, regulatory mapping validation |

---

## Success Criteria

### Minimum Viable Paper
- [ ] ComplianceMAS system with all 5 compliance features working
- [ ] 200 scenarios with ground truth
- [ ] 3 baselines evaluated
- [ ] Compliance Score >90% for ComplianceMAS
- [ ] Clear differentiation from MAGPIE in related work
- [ ] Code and data released

### Stretch Goals
- [ ] Ablation study (4 variants)
- [ ] Per-regulation breakdown (R01-R15 scores)
- [ ] Latency/cost analysis
- [ ] Integration guide for Letta/LangMem

---

## Risks and Mitigations

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Scope creep | High | High | Feature freeze Week 6; defer nice-to-haves |
| Scenario quality | Medium | High | Use templates; domain expert review on 20% sample |
| Presidio integration issues | Medium | Medium | Regex fallback always available |
| Paid API costs overrun | Low | Medium | Cache aggressively; cap at 120 scenarios |
| Student availability | Medium | Medium | Clear task ownership; weekly syncs |
| MAGPIE overlap concerns from reviewers | Low | Medium | Strong differentiation in Section 2 |

---

## Approvals

| Role | Name | Date | Signature |
|------|------|------|-----------|
| Project Lead | | | |
| Faculty Advisor | | | |
| Student A | | | |
| Student B | | | |
| Student C | | | |
| Student D | | | |

---

*Document Version: 1.0*  
*Last Updated: 2026-02-01*
