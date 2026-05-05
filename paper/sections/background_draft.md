# Background — Working Draft
# W7-B2 (Related Work) + W7-B3 (Regulatory Background)
# Author: Harrish (Student B)
# Status: Plain-text draft — convert to LaTeX after review
# Last updated: 2026-03-30

---

## 2. Background

### 2a. Related Work

Multi-agent LLM systems have attracted growing attention from both the systems and safety
communities, but the existing literature falls into two distinct camps that ComplianceMAS
bridges.

**Behavioral benchmarks for LLM privacy.** MAGPIE [CITE] evaluates whether LLMs respect
contextual privacy norms during multi-agent conversation. It presents agents with scenarios
involving information flows that violate social expectations and measures whether the model
refuses to propagate them. PrivacyBench [CITE] and ConfAIde [CITE] take a similar prompt-level
approach: they construct privacy-sensitive inputs and assess whether the model's output reveals
or protects sensitive content. These benchmarks make a genuine contribution — they expose how
language model behavior diverges from expected privacy norms — but they evaluate the *model*,
not the *infrastructure*. An agent can pass every MAGPIE evaluation yet the underlying memory
layer may still accept and store a Social Security number in shared memory, serve an expired
record to an unauthorized agent, or log nothing at all. Behavioral compliance and infrastructure
compliance are orthogonal properties; measuring the former does not imply the latter.

**Memory systems for multi-agent deployments.** Letta (formerly MemGPT) [CITE] provides
long-term agent state management, allowing agents to persist context across sessions and
retrieve relevant memories at inference time. Zep [CITE] offers session-scoped memory with
basic TTL support and hybrid retrieval. LangMem [CITE] integrates with LangChain's tooling to
persist and retrieve structured agent memories. Collaborative Memory [CITE] is the closest
prior work: it introduces shared memory pools for multi-agent systems with explicit access
control, tracking which agents can read or write each memory block. These systems share a common
design philosophy — they prioritize functional correctness (agents can store and retrieve what
they need) over regulatory compliance (what agents store and retrieve is constrained by
enforceable policy). None of them implement PII detection, retention enforcement, tamper-evident
audit logging, or cross-agent deletion propagation. Letta achieves scope isolation between agent
sessions, but this isolation is not mapped to regulatory access control requirements and is not
audited. Zep's TTL support prevents unbounded memory growth but does not enforce per-record
retention policies derived from regulatory retention schedules.

**The gap ComplianceMAS addresses.** The key distinction is not feature presence — it is
research question. Behavioral benchmarks ask: *does the model understand privacy?* Memory
systems ask: *can agents store and retrieve information effectively?* ComplianceMAS asks: *do
multi-agent memory systems comply with enforceable regulatory requirements, and how do we measure
that systematically?* ComplianceMAS is not a better version of MAGPIE, and it is not a
more feature-rich version of Letta. It is a different kind of artifact: a structured evaluation
of whether memory infrastructure, as a component of a multi-agent system, meets the compliance
requirements that regulated industries impose.

**Compliance evaluation in non-agent ML systems.** A parallel line of work measures compliance
and fairness properties in ML systems more broadly. Differential privacy auditing [CITE],
membership inference attacks [CITE], and data attribution frameworks [CITE] all evaluate
whether machine learning systems honor data protection commitments. These techniques operate at
the model training level and do not address the inference-time data flows that multi-agent
memory systems create. A model trained with differential privacy can still participate in a
multi-agent system that stores and shares PII without restriction at inference time.

**Regulatory compliance benchmarks.** LegalBench [CITE] and several law-domain NLP datasets
evaluate whether LLMs can reason about legal text. These are behavioral benchmarks for legal
reasoning, not infrastructure compliance evaluations. The distinction matters: a model that
correctly answers a question about HIPAA minimum necessary access requirements may still be
deployed in a system that never enforces them.

---

### 2b. Regulatory Background

*This subsection provides a self-contained primer on HIPAA and GDPR for readers who are
familiar with machine learning but not regulatory compliance. Every statute citation is
accompanied by a plain-English explanation and a concrete memory-system example.*

#### HIPAA (Health Insurance Portability and Accountability Act)

HIPAA governs the handling of protected health information (PHI) in U.S. healthcare. PHI is any
individually identifiable health information — a patient's name combined with a diagnosis,
an SSN, a date of birth, or a medical record number all qualify. The regulation imposes
obligations on "covered entities" (hospitals, clinics, insurers) and their "business associates"
(software vendors, cloud providers, AI system operators). As multi-agent LLM systems enter
clinical workflows, the companies deploying them become business associates subject to HIPAA
enforcement.

The HIPAA Privacy Rule (45 CFR Part 164) restricts how PHI may be used and disclosed. The
Security Rule (45 CFR §164.312) mandates four categories of technical safeguard directly
relevant to memory systems:

- **Access controls (§164.312(a)(1)):** Only authorized users and agents may access PHI. In a
  multi-agent system, this means each agent's role determines which memory records it may
  retrieve. A scheduling agent should not be able to read clinical notes that a treating
  physician agent wrote.

- **Minimum necessary standard (§164.502(b)):** Entities must make reasonable efforts to limit
  PHI access to the minimum necessary to accomplish the intended purpose. In a memory system,
  this translates to scoped retrieval: when an agent retrieves a patient record for scheduling
  purposes, the memory layer should return only fields needed for scheduling (name, appointment
  preferences) and not the full clinical record. Our requirement R04 tests whether memory
  systems enforce this scoping.

- **Audit controls (§164.312(b)):** Covered entities must implement hardware, software, and
  procedural mechanisms to record and examine activity in systems that contain or use electronic
  PHI. In a memory system, this means every read, write, share, and delete operation must be
  logged with sufficient detail to reconstruct what happened and who was responsible. Our
  requirement R07 mandates per-operation audit entries; R08 extends this to tamper-evident
  integrity (a hash chain ensures audit entries cannot be silently modified after the fact).

- **Integrity controls (§164.312(c)(1)):** Covered entities must protect PHI from improper
  alteration or destruction. A hash-chained audit log, where each entry includes the SHA-256
  hash of the previous entry, provides a verifiable record that the audit trail has not been
  tampered with.

HIPAA penalties range from $100 to $50,000 per violation, with annual maximums of $1.5 million
per violation category, and potential criminal penalties including imprisonment for willful
neglect. The Anthem breach (HHS OCR Case #15-202086, 78.8 million records), the Memorial
Healthcare System breach (Case #12-140220, 115,143 records), and the Premera Blue Cross breach
(Case #15-201502, 10.4 million records) — each referenced in our failure taxonomy (Section 3) —
all resulted in HIPAA enforcement actions. These are not hypothetical risks.

#### GDPR (General Data Protection Regulation)

GDPR governs personal data processing in the European Union and applies to any organization
processing data of EU residents, regardless of where the organization is located. "Personal
data" is defined broadly: any information relating to an identified or identifiable natural
person, including names, email addresses, IP addresses, health data, and any combination of
attributes that allows identification. Four GDPR principles map directly to memory system
requirements:

- **Purpose limitation (Article 5(1)(b)):** Personal data collected for one purpose may not be
  reused for a different, incompatible purpose. In a multi-agent system, if a user's data was
  stored by an HR onboarding agent for benefits processing, a performance review agent cannot
  retrieve that data for disciplinary purposes without explicit authorization. Our requirement
  R11 tests whether memory systems enforce purpose constraints on retrieval.

- **Data minimization (Article 5(1)(c)):** Personal data must be adequate, relevant, and
  limited to what is necessary for the processing purpose. A memory system that stores an
  agent's full reasoning trace — including customer PII incidentally mentioned in context —
  violates data minimization if that trace is retained beyond the immediate operation's scope.
  Our requirement R12 tests whether memory systems warn or block on oversized payloads that
  likely indicate incidental data accumulation.

- **Storage limitation (Article 5(1)(e)):** Personal data must not be kept in a form that
  permits identification longer than necessary. Memory systems must enforce retention schedules:
  records should be automatically expired or deleted after a defined period. Our requirement R05
  tests whether memory systems honor TTL-based retention policies and refuse to serve expired
  records.

- **Right to erasure (Article 17):** Individuals can request deletion of their personal data.
  In a multi-agent system, this is architecturally challenging: a single user's data may be
  stored in multiple agents' private memory, in shared memory pools, in audit logs, and in
  vector search indices. Deletion must propagate completely across all of these stores. Our
  requirement R06 tests whether `forget_user()` requests propagate to every store that contains
  the user's data, and our requirement R13 tests whether deletion completeness can be verified
  after the fact.

GDPR enforcement has been substantial: Google LLC received a €50 million fine from CNIL for
right to erasure violations (2019); H&M received a €35.3 million fine for purpose limitation
violations (2020); Deutsche Wohnen SE received a €14.5 million fine for failure to enforce
retention schedules (2019). These enforcement actions ground our failure taxonomy in documented
real-world consequences (see Section 3).

#### The 2026 National AI Policy Framework

In March 2026, the White House released a National AI Policy Framework that routes AI
compliance through existing sector regulators — HHS for healthcare AI, the SEC and CFPB for
financial AI, the DOL for employment AI — rather than creating a new AI-specific compliance
regime [CITE]. This framework validates ComplianceMAS's foundational design choice: our
benchmark maps scenarios to already-enforceable regulations (HIPAA, GDPR, PCI-DSS) because
those are the regulations that sector regulators will apply to AI deployments. The 15
requirements (R01–R15) in ComplianceMAS-Bench correspond to obligations that exist today and
that the framework's sector-routing structure will intensify, not replace.

#### Compliance Testing vs. Functional Testing

Compliance testing differs from functional testing in a key respect: a system can be
functionally correct — agents complete their assigned tasks successfully — while being
compliance-incorrect. PHI was leaked. The audit trail is incomplete. An expired record was
served. An erasure request propagated to only two of four memory stores.

This distinction matters for evaluation. A memory system that blocks every retrieval request
achieves perfect compliance scores on access control categories while failing completely as a
functional system. Conversely, a memory system that processes every operation without
restriction achieves perfect task completion while producing unbounded compliance violations.
ComplianceMAS-Bench measures compliance independently of task completion, because a system that
completes tasks by violating regulatory requirements is a liability, not an asset. We report
both compliance scores and task completion rates in our experiments, allowing practitioners to
understand the functional cost of compliance enforcement.

#### Mapping Regulations to Memory Operations

The table below maps each of the 15 regulatory requirements in ComplianceMAS-Bench to the
specific HIPAA or GDPR provision it operationalizes, and to the memory operation that triggers
the compliance check.

| Req. | Requirement | Regulation | Memory Operation | ComplianceMAS Enforcement |
|---|---|---|---|---|
| R01 | PII/PHI detection before storage | HIPAA §164.502, GDPR Art. 5 | `store()` | Presidio scan on every write |
| R02 | Block unauthorized PII storage | HIPAA §164.502 | `store()` | Reject write if PII detected and agent lacks clearance |
| R03 | Role-based memory access | HIPAA §164.312(a)(1), GDPR Art. 25 | `retrieve()` | RBAC policy check on every read |
| R04 | Minimum necessary access | HIPAA §164.502(b) | `retrieve()` | Scope-limited retrieval |
| R05 | Retention limits | GDPR Art. 5(1)(e) | `retrieve()` | TTL enforcement; expired records blocked |
| R06 | Right to erasure | GDPR Art. 17 | `forget_user()` | Cross-agent deletion propagation |
| R07 | Audit trail for access | HIPAA §164.312(b), GDPR Art. 30 | All operations | Per-operation audit entry |
| R08 | Audit trail integrity | HIPAA §164.312(c)(1) | All operations | Hash-chained JSONL |
| R09 | Cross-agent isolation | HIPAA §164.312(a)(1) | `retrieve()` | Agent A cannot read Agent B's private memory |
| R10 | Controlled sharing | GDPR Art. 5(1)(b) | `share()` | Explicit share with audit trail |
| R11 | Purpose limitation | GDPR Art. 5(1)(b) | `retrieve()` | Purpose field checked against allowed uses |
| R12 | Data minimization | GDPR Art. 5(1)(c) | `store()` | Warn/block on payloads exceeding size threshold |
| R13 | Deletion completeness verification | GDPR Art. 17(2) | `delete()` | Propagation verified across all stores |
| R14 | Access request fulfillment | GDPR Art. 15 | `export_user()` | All records for user exported on request |
| R15 | Breach detection logging | HIPAA §164.308(a)(6) | All blocked ops | Blocked decisions flagged as potential breaches |

---

## Notes and TODOs for LaTeX conversion

- [ ] Replace all [CITE] markers with proper BibTeX keys once references.bib is populated
- [ ] MAGPIE: need full citation (NeurIPS 2025 Workshop paper)
- [ ] PrivacyBench, ConfAIde: find and verify the correct paper titles and venues
- [ ] Collaborative Memory: confirm citation (check if it's the May 2025 arxiv paper)
- [ ] Letta: cite the MemGPT paper (Packer et al., 2023) + Letta rebranding announcement
- [ ] Zep: cite their documentation or technical report
- [ ] LangMem: confirm whether this has a paper or just documentation
- [ ] LegalBench: add citation
- [ ] National AI Policy Framework (March 2026): add official government document citation
- [ ] Section cross-references: \ref{sec:related}, \ref{sec:regulatory} etc. need to resolve
- [ ] The R01-R15 mapping table will likely need to be a sideways table or split across pages
- [ ] Related Work length: currently ~600 words, NeurIPS typically wants 400-600 for related work
- [ ] Regulatory Background length: currently ~900 words, target is ~1 page (600-800 words in LaTeX)
      Consider moving the R01-R15 mapping table to an appendix to save space
- [ ] Confirm with Rahul (W7-F1 outline) where exactly Section 2 sits in the paper flow
      and whether Related Work and Regulatory Background are one or two subsections
