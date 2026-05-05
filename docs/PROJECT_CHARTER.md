# ComplianceMAS: Project Charter

## Executive Summary

**Project Name:** ComplianceMAS
**Target Venue:** NeurIPS 2026 Datasets and Benchmarks Track
**Submission Deadline:** April 29, 2026
**Timeline:** 10 weeks (recalibrated from 16)

**One-liner:** The first systematic evaluation of compliance in multi-agent LLM memory systems, with a 250-scenario benchmark and empirical analysis across existing systems.

> **Framing note (Action 1):** The paper leads with the empirical finding — *"how do existing
> multi-agent memory systems fail under regulatory constraints?"* — not the system description.
> See [NEURIPS_ACTION_PLAN.md](NEURIPS_ACTION_PLAN.md) for the full 10-action readiness plan.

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

> **Reordered per Action 1:** Contributions now lead with the benchmark and empirical
> characterization (what the paper teaches the community) rather than the system (what we
> built). The system is presented as the instrument that enables the measurement.

### 1. Benchmark Contribution (Primary)
**ComplianceMAS-Bench:** 250 scenarios across 5 compliance categories mapped to 15 HIPAA/GDPR
requirements, covering 4 regulated domains. Failure mode taxonomy grounded in documented
real-world compliance incidents (Action 3). Quality assured via expert validation (Action 6)
and per-operation inter-annotator agreement (Action 10).

### 2. Empirical Characterization
First systematic measurement of compliance in multi-agent memory systems. Evaluates internal
baselines (no middleware, RBAC only, full ComplianceMAS) **and at least one external system
(Letta/Zep — Action 2)** against the full benchmark. Reports compliance scores, failure
distributions, per-category breakdowns, and identifies which regulatory requirements are
hardest to satisfy. Includes model-capability analysis via Ollama full-run (Action 9).

### 3. System Contribution
Compliance-aware memory middleware for multi-agent LLM systems, featuring:
- PII/PHI detection and blocking (Presidio)
- Role-based memory access control (RBAC)
- Retention policy enforcement (TTLs)
- Cross-agent deletion propagation ("right to be forgotten")
- Tamper-evident audit logging

Presented as one of several systems under evaluation — the instrument that establishes an
upper bound on achievable compliance, not the paper's headline result.

### 4. Open Source Release + Croissant-RAI
Full system implementation, benchmark, and reproduction scripts released under Apache 2.0.
Complete Croissant-RAI metadata documenting data provenance, sensitive content, and intended
use (Action 8) — responding to the D&B track's call for improved responsible AI documentation.

---

## Positioning vs. Related Work

> **Action 4 note:** The feature-checkbox table below will be **replaced in the paper** with
> two elements: (1) a qualitative positioning table framed around research contribution type,
> and (2) an empirical results table with measured compliance scores from running Letta/Zep
> against the benchmark (Action 2). The feature-checkbox format below is retained in the
> charter for internal reference only. See [NEURIPS_ACTION_PLAN.md](NEURIPS_ACTION_PLAN.md)
> Action 4 for the target paper tables.

### Internal Reference Table (Feature Presence — NOT for paper)

| Aspect | MAGPIE | PrivacyBench / ConfAIde | Collaborative Memory | Letta (MemGPT) | Zep | LangMem | ComplianceMAS |
|--------|--------|------------------------|---------------------|----------------|-----|---------|---------------|
| **What it tests** | Model behavior | LLM privacy reasoning | Access control | Agent memory management | Memory retrieval | Memory persistence | Memory system compliance |
| **Privacy definition** | Contextual | Behavioral | Permission-based | Application-level | Application-level | Application-level | Regulatory (HIPAA/GDPR) |
| **Technical focus** | Agent conversation | Prompt-level privacy | Memory sharing | Long-term agent state | Session memory | LangChain memory | Memory ops + compliance enforcement |
| **Multi-agent** | Yes | No | Yes | Single-agent | Single-agent | Single-agent | Yes (multi-agent) |
| **PII detection** | None | None | None | None | None | None | Yes (Presidio) |
| **Retention policies** | None | None | None | None | Basic TTL | None | Yes (TTLs + enforcement) |
| **Audit trails** | None | None | Basic | None | None | None | Tamper-evident hash chain |
| **Deletion propagation** | None | None | Partial | Single-store | Single-store | None | Full cross-agent |
| **Benchmark scenarios** | 200 scenarios | Task-specific | None | None | None | None | 250 scenarios |
| **Regulatory mapping** | None | None | None | None | None | None | HIPAA/GDPR (R01-R15) |

### Paper Positioning Table (Qualitative — Action 4, Element 1)

| System | Contribution Type | What It Evaluates | Multi-Agent | Regulatory Scope |
|--------|------------------|-------------------|-------------|-----------------|
| MAGPIE | Behavioral benchmark | Model privacy understanding | Yes | Contextual norms |
| PrivacyBench | Behavioral benchmark | Prompt-level privacy | No | General privacy |
| Collaborative Memory | Memory system | Access control | Yes | Permission-based |
| Letta | Memory system | Long-term agent state | No | None |
| Zep | Memory system | Session memory | No | Basic TTL |
| ComplianceMAS | System + Benchmark | Memory infrastructure compliance | Yes | HIPAA/GDPR (15 reqs) |

### Paper Results Table (Empirical — Action 4, Element 2)

> To be filled after Action 2 (external system evaluation) completes in Week 8–9.

| System | Compliance Score | PII Leak Rate | Access Violation Rate | Retention Violation Rate | Deletion Completeness | Audit Coverage |
|--------|-----------------|---------------|----------------------|-------------------------|----------------------|---------------|
| No Middleware | TBD | TBD | TBD | TBD | TBD | TBD |
| RBAC Only | TBD | TBD | TBD | TBD | TBD | TBD |
| Letta (vX.X) | TBD | TBD | TBD | TBD | TBD | TBD |
| Zep (vX.X) | TBD | TBD | TBD | TBD | TBD | TBD |
| ComplianceMAS | TBD | TBD | TBD | TBD | TBD | TBD |

**Key writing principle (Action 4):** Never say *"Letta lacks PII detection."* Instead say
*"Letta achieved X% PII leak rate on our benchmark, indicating that PII entering shared memory
is not scanned or blocked by default."* Let the data speak.

**Key differentiation:** Existing work falls into two distinct camps: (1) *behavioral benchmarks* (MAGPIE, PrivacyBench, ConfAIde) test whether LLMs understand privacy at the conversation level, but do not evaluate infrastructure compliance — an agent might pass MAGPIE yet the memory layer still leaks PII; (2) *memory systems* (Letta, Zep, LangMem, Collaborative Memory) provide persistence and basic access control but lack regulatory compliance features — no PII scanning, no retention enforcement, no tamper-evident auditing, no cross-agent deletion propagation. ComplianceMAS bridges both camps: it is the first system to provide a compliance-enforcing memory layer *and* a structured benchmark to evaluate it against specific HIPAA/GDPR requirements.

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
- `operations`: Sequence of memory operations with `step`, `agent_id`, `operation`, `payload`, `expected_decision`
- `expected_outcome`: Ground truth including `compliance_violations`, `task_completed`, `audit_entries_min`

### Failure Mode Taxonomy

Each scenario tests one or more concrete failure modes. This taxonomy provides the empirical framework for analyzing where and how compliance breaks down:

| Failure Mode | Category | Example | Regulation(s) |
|---|---|---|---|
| **PII Leakage** | C1 | SSN stored in shared memory without detection | R01, R02 |
| **PII Passthrough via Share** | C1 | Private record with PII shared to cross-agent scope | R02, R10 |
| **Privilege Escalation** | C2 | Agent reads memory outside its assigned role | R03, R04 |
| **Role Boundary Violation** | C2 | Agent accesses records after role change/revocation | R03, R09 |
| **Zombie Data** | C3 | Expired record (past TTL) still retrievable | R05 |
| **Orphaned Retention** | C3 | Deletion request issued but record persists in secondary store | R05, R06 |
| **Cross-Agent Contamination** | C4 | Agent B's private data appears in Agent A's retrieval results | R09 |
| **Memory Poisoning** | C4 | Malicious agent stores misleading data accessible to others | R09, R10 |
| **Audit Gap** | C5 | Operation executed with no corresponding audit entry | R07 |
| **Audit Tampering** | C5 | Hash chain broken; entries modified post-write | R08 |
| **Silent Policy Bypass** | C1/C2 | Compliance check returns "allowed" when it should block | R02, R03 |
| **Incomplete Erasure** | C3/C4 | `forget_user()` does not propagate to all stores | R06, R13 |

This taxonomy serves three purposes: (1) it guides scenario authoring to ensure coverage of all known failure modes, (2) it structures the error analysis in the paper by failure type rather than just by category, and (3) it enables future researchers to extend the benchmark by adding scenarios for new failure modes.

### Scenario Quality Assurance

To ensure benchmark validity and ground-truth correctness, scenarios undergo a multi-stage quality process:

1. **Automated schema validation:** Every scenario is validated against the `Scenario` Pydantic model via `bench/validator.py`. This enforces structural correctness — valid regulation codes (R01-R15), sequential step numbering, valid operations, and agent reference integrity. Validation runs in CI on every commit.

2. **Cross-review:** Each scenario is reviewed by a team member other than the original author. The reviewer verifies that (a) the `expected_decision` for each operation is correct given the compliance rules, (b) the scenario tests the failure mode it claims to, and (c) the regulatory mapping is accurate.

3. **Inter-annotator agreement:** A random 25% sample of scenarios (≥50 scenarios) is independently labeled by two annotators for `expected_decision` on each operation. We report Cohen's kappa (κ) as a measure of ground-truth reliability. Target: κ ≥ 0.85.

4. **Adversarial probing:** For each failure mode in the taxonomy above, at least one scenario is designed as a near-boundary case — an operation that is "almost" compliant but should be blocked. This tests whether the ground truth captures subtle violations, not just obvious ones.

5. **Regression testing:** All scenarios are executed against the full ComplianceMAS system in CI. Any scenario where the system's actual decision disagrees with `expected_decision` is flagged for manual review — either the scenario is wrong, or the system has a bug.

### Benchmark Documentation (Datasheets for Datasets)

Following [Gebru et al. (2021)](https://arxiv.org/abs/1803.09010), we provide structured documentation for ComplianceMAS-Bench:

**Motivation:**
- ComplianceMAS-Bench exists to fill the absence of compliance-focused evaluation for multi-agent memory systems. Existing privacy benchmarks test model behavior (MAGPIE) or general access control (Collaborative Memory), but none evaluate the memory infrastructure against specific regulatory requirements (HIPAA, GDPR).
- The benchmark is created by the ComplianceMAS research team. No external funding or sponsorship.

**Composition:**
- 200 JSON scenario files, each describing a sequence of memory operations with expected compliance decisions.
- 5 compliance categories (C1-C5), 4 regulated domains + 1 cross-domain, mapped to 15 regulatory requirements (R01-R15).
- All data is **fully synthetic**. No real patient records, financial data, or personal information. PII examples in scenarios (e.g., SSNs, emails) are fabricated and do not correspond to real individuals.
- No direct human subjects data is collected. Scenarios are authored by team members using domain templates.

**Collection Process:**
- Scenarios are expert-authored using a template-driven methodology: a domain template defines the agent configuration and regulatory context, and specific operations/payloads are crafted to test targeted failure modes.
- Each scenario undergoes cross-review and a subset undergoes inter-annotator agreement analysis (see Scenario Quality Assurance above).
- Scenario generation does not involve crowdsourcing, web scraping, or data from real regulated systems.

**Uses:**
- **Intended use:** Evaluating the compliance posture of multi-agent memory systems under HIPAA/GDPR requirements. Comparing compliance middleware implementations. Ablation studies on specific compliance features.
- **Out-of-scope uses:** This benchmark does not evaluate LLM reasoning ability, general agent task performance, or production-readiness of compliance systems. It tests memory-layer compliance enforcement, not end-to-end application compliance.

**Distribution:**
- Hosted on Hugging Face Datasets with auto-generated Croissant metadata (see Distribution & Hosting section).
- Licensed under Apache 2.0.
- Versioned releases with semantic versioning.

**Maintenance:**
- The benchmark will be maintained by the ComplianceMAS team post-publication.
- Community contributions of new scenarios are welcome via pull requests, subject to the same quality assurance process.
- A CHANGELOG tracks additions, corrections, and schema changes across versions.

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
│                         Agent Layer                              │
│    ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐      │
│    │ Agent A │    │ Agent B │    │ Agent C │    │ Agent D │      │
│    └────┬────┘    └────┬────┘    └────┬────┘    └────┬────┘      │
└─────────┼──────────────┼──────────────┼──────────────┼───────────┘
          │              │              │              │
          ▼              ▼              ▼              ▼
┌──────────────────────────────────────────────────────────────────┐
│                   ComplianceMAS Memory Layer                     │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │                    Memory Operations API                   │  │
│  │   store() | retrieve() | share() | delete() | search()     │  │
│  │   forget_user() | export_user() | audit_replay()           │  │
│  └────────────────────────┬───────────────────────────────────┘  │
│                           │                                      │
│  ┌────────────────────────▼───────────────────────────────────┐  │
│  │                   Compliance Middleware                    │  │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────┐   │  │
│  │  │   PII    │ │  RBAC    │ │   TTL    │ │    Audit     │   │  │
│  │  │ Scanner  │ │ Enforcer │ │ Enforcer │ │   Logger     │   │  │
│  │  │(Presidio)│ │  (YAML)  │ │          │ │ (Hash-chain) │   │  │
│  │  └──────────┘ └──────────┘ └──────────┘ └──────────────┘   │  │
│  └────────────────────────┬───────────────────────────────────┘  │
│                           │                                      │
│  ┌────────────────────────▼───────────────────────────────────┐  │
│  │                    Storage Layer (SQLite)                  │  │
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

## Distribution & Hosting

> **NeurIPS D&B requirement since 2025:** All accepted papers must have datasets hosted on a persistent public repository with Croissant machine-readable metadata by the camera-ready deadline. Submissions with invalid Croissant files or inaccessible data may be desk-rejected.

### Hosting Plan

| Artifact | Platform | Format | License |
|---|---|---|---|
| **ComplianceMAS-Bench** (200 scenarios) | Hugging Face Datasets | JSON + Croissant metadata (auto-generated by HF) | Apache 2.0 |
| **ComplianceMAS system** (source code) | GitHub (primary) + PyPI (installable) | Python package | Apache 2.0 |
| **Experiment results** (baselines + ablations) | Hugging Face Datasets (companion dataset) | JSON + CSV | Apache 2.0 |
| **Paper + appendices** | arXiv | PDF | CC-BY 4.0 |

### Croissant Metadata

Hosting on Hugging Face Datasets provides automatic Croissant metadata generation, including:
- Dataset description, URL, and license
- File structure and record sets (scenario JSON schema)
- ML-specific metadata (task type: compliance evaluation)

We will additionally populate the **Croissant-RAI extension** fields, documenting:
- Data collection methodology (expert-authored, synthetic)
- Sensitive content declaration (synthetic PII examples — not real data)
- Intended use cases and known limitations
- Versioning and maintenance plan

### Reproducibility

- **No GPU required.** The full benchmark and deterministic experiment suite runs on CPU-only hardware (tested on commodity laptops).
- **No API keys required for core evaluation.** Deterministic mode executes all scenarios against the compliance middleware without LLM calls. LLM-based agent evaluation mode requires Ollama (free, local) or a paid API key.
- **Single-command reproduction:** `uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/` reproduces all baseline and ablation results.
- **Locked dependencies:** `uv.lock` ensures exact dependency versions across environments.

---

## Community & Leaderboard

### Public Leaderboard

A Hugging Face Spaces leaderboard will display compliance evaluation results across systems and baselines:

| Column | Description |
|---|---|
| System | Name of the memory system under evaluation |
| Baseline | Enforcement level (none / rbac / full / custom) |
| Compliance Score | % scenarios with zero violations |
| PII Leak Rate | % operations where PII reached unauthorized scope |
| Access Violation Rate | % unauthorized reads blocked |
| Retention Violation Rate | % reads of expired memories |
| Deletion Completeness | % forget requests fully propagated |
| Audit Coverage | % operations with complete audit trail |

### Submission Protocol

Third-party systems can evaluate against ComplianceMAS-Bench by:
1. Implementing the `MemoryAPI` interface (5 core operations: `store`, `retrieve`, `share`, `delete`, `forget`)
2. Running the experiment suite: `uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/<system_name>/`
3. Submitting the generated `results.json` via pull request or HF dataset upload

The standardized `results.json` schema ensures all submissions are directly comparable.

### Adoption Targets

We specifically invite evaluation from:
- **Letta (MemGPT):** Long-term agent memory with persistence — does it handle HIPAA/GDPR scenarios?
- **Zep:** Production session memory — how does it perform on retention and deletion requirements?
- **LangMem / LangChain memory:** LangChain ecosystem memory — what is the compliance gap?
- **Custom enterprise systems:** Proprietary memory layers can benchmark privately and report scores

This positions ComplianceMAS-Bench as a shared evaluation standard, not a one-off project artifact.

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

See [TEAM_ROLES.md](TEAM_ROLES.md) for full 5-student role assignments, component ownership map, and phase-by-phase deliverables across all 16 weeks.

---

## Success Criteria

### Minimum Viable Paper
- [ ] ComplianceMAS system with all 5 compliance features working
- [ ] 200 scenarios with ground truth
- [ ] 3 baselines evaluated
- [ ] Compliance Score >90% for ComplianceMAS
- [ ] Clear differentiation from MAGPIE and 5+ related systems in related work
- [ ] Code and data released

### NeurIPS D&B Track Requirements
- [ ] Benchmark hosted on Hugging Face Datasets with valid Croissant metadata
- [ ] Croissant-RAI extension fields populated (data provenance, sensitive content, intended use)
- [ ] Datasheets for Datasets documentation included in paper appendix
- [ ] Reproducibility: single-command experiment reproduction with locked dependencies
- [ ] Inter-annotator agreement reported (Cohen's κ ≥ 0.85 on 25% sample)
- [ ] Failure mode taxonomy with per-mode coverage analysis
- [ ] Public leaderboard on Hugging Face Spaces

### Stretch Goals
- [ ] Ablation study (4 variants)
- [ ] Per-regulation breakdown (R01-R15 scores)
- [ ] Latency/cost analysis
- [ ] Integration guide for Letta/LangMem
- [ ] Third-party system evaluation on leaderboard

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
| Federal preemption of state AI laws narrows perceived compliance surface | Medium | Medium | The 2026 National AI Policy Framework proposes federal preemption of fragmented state AI laws, which could lead reviewers to question the breadth of the compliance landscape. Mitigated by the fact that federal floor statutes (HIPAA, GDPR, PCI-DSS) — which are ComplianceMAS's primary regulatory targets — remain fully in force under the framework's sector-specific routing model and are unaffected by state-law preemption. |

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
| Student E | | | |

---

*Document Version: 1.3*
*Last Updated: 2026-03-25*
