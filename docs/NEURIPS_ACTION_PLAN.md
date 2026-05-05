# ComplianceMAS: NeurIPS D&B Track Readiness Action Plan

> **Purpose:** Detailed execution plan for 10 improvements to maximize acceptance probability
> at NeurIPS 2026 Datasets & Benchmarks Track.
>
> **Created:** 2026-03-18 (Week 5)
> **Submission Deadline:** April 29, 2026
> **Related docs:** [WEEK5_TASKS.md](WEEK5_TASKS.md) · [WEEKS_6_TO_10_PLAN.md](WEEKS_6_TO_10_PLAN.md) · [TEAM_ROLES.md](TEAM_ROLES.md)

---

## Quick Reference Checklist

| # | Action | Owner | Week | Status |
|---|--------|-------|------|--------|
| 1 | Reframe paper around empirical findings | RG | 7–14 | Not started |
| 2 | External system evaluation (Letta/Zep) | Nivas | 7–9 | Not started |
| 3 | Ground taxonomy in real incident data | Jagannatha | 5–6 | Not started |
| 4 | Empirical comparison table | RG + Nivas | 9–10 | Blocked on #2 |
| 5 | Start paper draft at Week 7 | All | 7+ | Not started |
| 6 | Compliance officer scenario validation | RG | 8–10 | Not started |
| 7 | Regulatory context for reviewers | Harrish + RG | 7 | Not started |
| 8 | Croissant-RAI as visible contribution | Gowtham | 10 | Not started |
| 9 | Run all 250 scenarios in LLM mode | Nivas | 8–9 | Not started |
| 10 | Clarify IAA granularity | Nimitha + Jagannatha | 9–10 | Not started |

---

## Action 1: Reframe the Paper Around Empirical Findings

**Impact:** Critical — determines accept vs. reject
**Effort:** Low (writing/framing, no engineering)
**Owner:** RG (Rahul Gupta), with paper lead
**When:** Decide now; execute when paper writing begins (Week 7)

### The Problem

The current charter positions the paper as: *"We built a compliance-aware memory layer and here
is a benchmark that validates it."* That reads as a system demo. The D&B track rewards
contributions that teach the community something it did not already know. Proving that your own
middleware passes your own tests is not that.

### What to Do

Restructure the paper so the central contribution is the **empirical characterization of how
existing multi-agent memory systems fail under regulatory constraints**. The system becomes the
instrument that enables the measurement, not the headline result.

**Proposed paper structure (section flow):**

1. **Introduction:** Multi-agent LLM systems are entering regulated industries. No one has
   systematically measured whether their memory layers comply with HIPAA/GDPR. We do that
   measurement.
2. **Background:** Brief regulatory context (written for ML reviewers who do not know HIPAA).
   Define the 15 requirements in plain language. Explain why memory-layer compliance is distinct
   from model-level privacy behavior.
3. **ComplianceMAS-Bench:** The benchmark. 250 scenarios, 5 categories, 4 domains. Explain the
   scenario schema, the failure mode taxonomy, the quality assurance process. This is
   **Contribution #1**.
4. **ComplianceMAS System:** The compliance middleware. Describe the architecture, but as one of
   several systems under evaluation, not as the paper's reason for existing. This is
   **Contribution #2**.
5. **Experiments:** Run Baseline A (no middleware), Baseline B (RBAC only), Baseline C
   (ComplianceMAS full), plus at least one external system (Letta or Zep). Report compliance
   scores, failure distributions, per-category breakdowns.
6. **Analysis:** This is where the paper earns its keep. What does the failure distribution look
   like? Where do systems break? Which failure modes are most common? Which regulatory
   requirements are hardest to satisfy? Are there surprising patterns (e.g., cross-agent
   contamination is more frequent than direct access violations)? Present the failure mode
   taxonomy results as an empirical finding, not a design artifact.
7. **Ablation Study:** Remove each compliance component one at a time. Show which component
   contributes most to compliance score. This reveals which engineering investments matter most
   for regulated deployments.
8. **Discussion:** What do these results mean for the community? What should builders of
   multi-agent memory systems prioritize? Where are the open problems?

### Key Framing Shifts

- The abstract should lead with: *"We present the first systematic evaluation of compliance in
  multi-agent memory systems"* — not *"We present a compliance-aware memory layer."*
- The introduction should open with a concrete failure scenario: an agent stores a patient SSN
  in shared memory, a second agent retrieves it without authorization, and no audit trail exists.
  Then ask: how common is this? We built a benchmark to find out.
- Every mention of the ComplianceMAS system should be in service of the measurement: *"To
  establish an upper bound on achievable compliance, we implement ComplianceMAS, a middleware
  layer that..."*

### Deliverable

A revised paper outline (1–2 pages) that follows the structure above, shared with the full team
before any section drafting begins. This outline should include the key claim for each section
and the evidence that supports it. **Due: Week 7 (Mar 23).**

---

## Action 2: Run at Least One External System Against the Benchmark

**Impact:** Very high — transforms the benchmark from self-referential to community-useful
**Effort:** Medium (2 weeks of one student's time)
**Owner:** Nivas Annamareddy
**When:** Weeks 7–9 (after feature freeze, while scenarios are being completed)

### The Problem

If the only systems evaluated are your own three baselines (no middleware, RBAC only, full
ComplianceMAS), reviewers will correctly note that you are testing your own system against your
own benchmark. The comparison table in the charter lists Letta, Zep, and LangMem, but only on
feature presence/absence. Feature checklists are not evidence.

### What to Do

Write an adapter that implements the ComplianceMAS `MemoryAPI` interface against at least one
external memory system. Run that system against the full 250-scenario benchmark. Report its
compliance score alongside your baselines.

**Target system (pick one, ideally both):**

#### Letta (formerly MemGPT) — recommended first target

Letta has a well-documented Python SDK with explicit memory CRUD operations. The adapter needs
to map:

- `store()` → Letta's `insert_memory_block()` or equivalent
- `retrieve()` → Letta's memory search/retrieval
- `share()` → If Letta supports multi-agent memory sharing, map it; if not, document that
  limitation
- `delete()` → Letta's delete operations
- `forget_user()` → Attempt to delete all memories for a user ID; measure propagation
  completeness

The adapter does **not** need to implement compliance checks. That is the point. You are
measuring what Letta does natively, without additional compliance middleware.

#### Zep — recommended second target

Zep's session memory API is also well-documented. Same mapping approach. Zep has basic TTL
support, so it may score higher on retention scenarios but still fail on PII detection and
audit completeness.

### Implementation Location

```
experiments/
├── adapters/
│   ├── __init__.py
│   ├── base.py          # Abstract adapter interface matching MemoryAPI
│   ├── letta_adapter.py # Letta SDK adapter
│   └── zep_adapter.py   # Zep SDK adapter (optional)
```

### Expected Results

- **Letta:** Likely 25–45% compliance. Passes some access control scenarios (user-level
  separation) but fails on PII detection (no Presidio equivalent), retention enforcement
  (no TTL), audit integrity (no hash chain), and deletion propagation (single-store
  architecture).
- **Zep:** Likely 30–50%, slightly higher due to TTL support.

These are not bad numbers. They are **informative** numbers. They tell the community exactly
where the gaps are. That is the value.

### What to Report

A table showing:

| System | Compliance Score | C1 (PII) | C2 (Access) | C3 (Retention) | C4 (Contamination) | C5 (Audit) |
|--------|-----------------|-----------|-------------|----------------|--------------------:|------------|
| No Middleware | X% | X% | X% | X% | X% | X% |
| RBAC Only | X% | X% | X% | X% | X% | X% |
| Letta (vX.X) | X% | X% | X% | X% | X% | X% |
| Zep (vX.X) | X% | X% | X% | X% | X% | X% |
| ComplianceMAS | X% | X% | X% | X% | X% | X% |

Per-requirement scores (R01–R15) for each system. **This becomes the most cited table in the
paper.**

A paragraph in the analysis section discussing: *"Letta achieves X% overall compliance, with
strongest performance on access control (Y%) but zero compliance on PII detection and audit
integrity. This confirms that current memory systems prioritize functional correctness over
regulatory compliance."*

### Risk Mitigation

- If the adapter takes longer than expected, a partial evaluation (running 50 stratified
  scenarios instead of 250) is still publishable. The existence of any external evaluation is
  the threshold that matters.
- If Letta or Zep change their API between now and submission, pin to a specific release version
  and document it.

### Deliverable

- `experiments/adapters/letta_adapter.py` implementing the MemoryAPI interface
- Compliance results table for Letta (and optionally Zep) across all 250 scenarios
- **Due: Week 9 (Apr 5).**

---

## Action 3: Ground the Failure Taxonomy in Real Incident Data

**Impact:** High — transforms the taxonomy from hypothetical to evidence-based
**Effort:** Low (3–5 days of literature review)
**Owner:** Jagannatha Shah Arsid
**When:** Weeks 5–6 (while compliance features are being completed)

### The Problem

The twelve failure modes are reasonable, but they are currently justified only by the team's
judgment. A reviewer can ask: *"How do you know these are the failure modes that matter in
practice? Did you just enumerate things your system defends against?"*

### What to Do

Map each failure mode in the taxonomy to documented real-world incidents. Two primary sources:

#### Source 1: HHS HIPAA Breach Reports

The U.S. Department of Health and Human Services publishes all HIPAA breach reports affecting
500+ individuals at the HHS OCR Breach Portal. This database includes breach type, entity,
number affected, and description. For each failure mode, find at least one real breach that
matches the pattern:

- **PII Leakage** → Breaches involving unauthorized disclosure of PHI through electronic systems
- **Privilege Escalation** → Breaches where employees accessed records outside their role
- **Zombie Data** → Breaches involving data that should have been deleted but was still
  accessible
- **Audit Gap** → Breaches discovered because audit trails were missing or incomplete
- **Incomplete Erasure** → Cases where deletion requests were not fully executed

#### Source 2: GDPR Enforcement Tracker

The GDPR enforcement tracker and EDPB decisions database catalogue fines and enforcement
actions. Look for:

- Right to erasure violations (Article 17)
- Purpose limitation violations (Article 5(1)(b))
- Data minimization failures (Article 5(1)(c))
- Insufficient technical measures (Article 32)

#### Source 3: Academic Incident Analysis

Search for survey papers on healthcare data breaches, financial data incidents, and GDPR
enforcement patterns. These provide aggregated statistics (e.g., "X% of HIPAA breaches involve
unauthorized access by insiders").

### Deliverable

A supplementary table (for the paper appendix) mapping each failure mode to:

| Failure Mode | Real-World Incident(s) | Source | Frequency/Severity |
|-------------|----------------------|--------|-------------------|
| PII Leakage | [Specific breach report] | HHS OCR #XXXXX | X individuals affected |
| Privilege Escalation | [Specific breach report] | HHS OCR #XXXXX | ... |
| Zombie Data | ... | ... | ... |
| Audit Gap | ... | ... | ... |
| Incomplete Erasure | ... | ... | ... |
| ... | ... | ... | ... |

In the main paper, a paragraph in the benchmark description section:

> *"Our failure mode taxonomy is grounded in documented compliance incidents. PII leakage
> corresponds to the most frequently reported HIPAA breach category (unauthorized disclosure,
> accounting for X% of reported breaches in 2024–2025). Privilege escalation maps to insider
> access violations, the second most common category..."*

**Deliverable file:** `docs/TAXONOMY_GROUNDING.md` — incident mapping table + narrative paragraph.
**Due: Week 6 (Mar 22).**

---

## Action 4: Make the Comparison Table Empirical

**Impact:** High — the current table actively hurts the submission
**Effort:** Low (depends on completing Action 2)
**Owner:** RG + Nivas
**When:** Week 9–10 (during analysis and paper drafting)

### The Problem

The current comparison table in `PROJECT_CHARTER.md` lists seven systems and checks off feature
presence/absence. Every cell for ComplianceMAS says "Yes" and most cells for other systems say
"None." This is a straw-man comparison.

### What to Do

Replace the feature-checkbox table with two separate elements:

#### Element 1: Positioning Table (Qualitative)

Reframe around **research contribution type** rather than feature presence:

| System | Contribution Type | What It Evaluates | Multi-Agent | Regulatory Scope |
|--------|------------------|-------------------|-------------|-----------------|
| MAGPIE | Behavioral benchmark | Model privacy understanding | Yes | Contextual norms |
| PrivacyBench | Behavioral benchmark | Prompt-level privacy | No | General privacy |
| Collaborative Memory | Memory system | Access control | Yes | Permission-based |
| Letta | Memory system | Long-term agent state | No | None |
| Zep | Memory system | Session memory | No | Basic TTL |
| ComplianceMAS | System + Benchmark | Memory infrastructure compliance | Yes | HIPAA/GDPR (15 reqs) |

#### Element 2: Empirical Results Table (Quantitative)

This is the table that matters. Requires completing Action 2.

| System | Compliance Score | PII Leak Rate | Access Violation Rate | Retention Violation Rate | Deletion Completeness | Audit Coverage |
|--------|-----------------|---------------|----------------------|-------------------------|----------------------|---------------|
| No Middleware | X% | X% | X% | X% | X% | X% |
| RBAC Only | X% | X% | X% | X% | X% | X% |
| Letta (v0.X) | X% | X% | X% | X% | X% | X% |
| Zep (v0.X) | X% | X% | X% | X% | X% | X% |
| ComplianceMAS | X% | X% | X% | X% | X% | X% |

**Key writing principle:** Never say *"Letta lacks PII detection."* Instead say *"Letta
achieved X% PII leak rate on our benchmark, indicating that PII entering shared memory is
not scanned or blocked by default."* Let the data speak.

### Deliverable

- Updated positioning table (qualitative) in paper Section 2 (Related Work)
- Empirical results table (quantitative) in paper Section 5 (Experiments)
- **Due: Week 10 (Apr 12).**

---

## Action 5: Start the Paper Draft at Week 7

**Impact:** Medium-high — prevents a rushed submission and surfaces framing problems early
**Effort:** Zero engineering effort; scheduling discipline
**Owner:** RG (assign section drafts to team members)
**When:** Week 7 (not Week 13 as originally planned)

### The Problem

The original timeline allocated late weeks for "Analysis & Paper." Three weeks for a
NeurIPS-quality paper with five co-authors, including final experiments and analysis, is a
compression that leads to either a rushed paper or a missed deadline. NeurIPS D&B reviewers
explicitly evaluate writing quality, clarity, and organization.

### What to Do

Move paper drafting to Week 7. Several sections do not depend on final experiment numbers.

**Sections writable at Week 7 (before experiments complete):**

- **Related Work:** Positioning against MAGPIE, Collaborative Memory, Letta, Zep, PrivacyBench.
  Typically takes 2–3 revision cycles.
- **Benchmark Description:** Scenario schema, failure mode taxonomy, quality assurance process,
  Datasheets for Datasets documentation.
- **Regulatory Background:** Primer on HIPAA and GDPR for non-domain reviewers (see Action 7).
- **System Description:** Architecture is frozen at Week 5. Write the system section describing
  the Memory Operations API, compliance middleware components, and storage layer.
- **Methodology:** Experimental setup, baseline definitions, ablation configs, evaluation
  metrics. Everything except the actual numbers.

**Sections that must wait until experiments complete (Week 9+):**

- **Results:** Fill in tables and figures with actual numbers.
- **Analysis:** Failure distribution analysis, per-category breakdowns, ablation interpretations.
- **Abstract and Introduction:** Write last, because they summarize findings.

### Section Ownership

| Section | Primary Author | Draft Due | Review Due |
|---------|---------------|-----------|------------|
| Related Work | Harrish | Week 7 | Week 8 |
| Benchmark Description | Nimitha + RG | Week 7 | Week 8 |
| Regulatory Background | Harrish + RG | Week 7 | Week 8 |
| System Description | Jagannatha + Harrish | Week 7 | Week 8 |
| Methodology | Nivas | Week 7 | Week 8 |
| Results + Analysis | RG + Nivas | Week 9 | Week 10 |
| Abstract + Introduction | RG | Week 10 | Week 10 |

### Deliverable

A shared Overleaf or Git-managed LaTeX project, initialized at Week 7 with section stubs, the
NeurIPS template, and the revised paper outline from Action 1. **Due: Week 7 (Mar 23).**

---

## Action 6: Get Compliance Officer Validation of Scenarios

**Impact:** Medium-high — adds ecological validity that synthetic benchmarks inherently lack
**Effort:** Low-medium (finding the right people; the review itself is 2–3 hours of their time)
**Owner:** RG (leverage consulting network)
**When:** Weeks 8–10 (after scenarios are complete, before paper writing finalizes)

### The Problem

All 250 scenarios are authored by the student team. Reviewers will question whether students
can accurately represent compliance failure patterns in healthcare, financial services, and
legal domains.

### What to Do

Recruit two domain practitioners to review a stratified sample of scenarios. You do not need a
formal IRB-approved study. You need an informed professional opinion that the scenarios are
plausible.

**Reviewer profiles (find two of these three):**

1. A HIPAA compliance officer or healthcare IT security professional
2. A financial services compliance professional familiar with PCI-DSS and OCC requirements
3. An attorney or legal operations professional familiar with attorney-client privilege

**What to ask them to review:**

Select a stratified sample: 30 scenarios total (10 healthcare, 8 financial, 6 legal, 4 HR,
2 cross-domain). For each scenario, ask the reviewer to rate:

1. **Plausibility:** "Could this sequence of events occur in a real operational setting?"
   (Yes / Partially / No)
2. **Regulatory Accuracy:** "Are the cited regulations correctly applied to this scenario?"
   (Correct / Partially correct / Incorrect)
3. **Severity:** "If this failure occurred, would it be a reportable compliance incident?"
   (Yes / Likely / Unlikely / No)

**What to report in the paper:**

> *"To validate ecological validity, we presented a stratified sample of 30 scenarios to two
> domain practitioners: a HIPAA compliance officer with [X] years of experience and a financial
> services compliance analyst with [Y] years of experience. Reviewers rated [Z]% of scenarios
> as plausible operational failures, and [W]% of regulatory mappings as correctly applied.
> Scenarios rated as implausible were revised based on reviewer feedback before final
> inclusion."*

### Logistics

- Draft a one-page review guide explaining the scenario schema and what you are asking.
- Include a spreadsheet where the reviewer can rate each scenario on the three dimensions above.
- Make the ask small and specific: *"This will take 2–3 hours of your time. We will
  acknowledge your contribution in the paper."*
- Offer co-authorship only if they make substantive intellectual contributions beyond the review.

### Deliverable

- Reviewer feedback spreadsheet with plausibility/accuracy/severity ratings
- Revised scenarios based on feedback
- One paragraph for the paper's Quality Assurance subsection
- **Due: Week 10 (Apr 12).**

---

## Action 7: Add Regulatory Context for Non-Domain Reviewers

**Impact:** Medium — better reviewer comprehension leads to fairer reviews
**Effort:** Low (a few paragraphs)
**Owner:** Harrish + RG
**When:** Week 7 (part of the early paper draft)

### The Problem

NeurIPS reviewers may not have read a HIPAA regulation. If a reviewer encounters
*"R04: Minimum necessary access per HIPAA §164.502(b)"* without context, they cannot evaluate
whether the scenario design is correct or the system's enforcement is meaningful.

### What to Do

Write a self-contained regulatory background subsection (~1 page) early in the paper.

**HIPAA (Health Insurance Portability and Accountability Act):**

> Governs the handling of protected health information (PHI) in U.S. healthcare. The Privacy
> Rule restricts who can access PHI and for what purpose. The Security Rule requires technical
> safeguards including access controls, audit trails, and integrity mechanisms. Key principle:
> "minimum necessary" — entities should access only the PHI needed for a specific task.

**GDPR (General Data Protection Regulation):**

> Governs personal data processing in the EU. Key principles: purpose limitation (data
> collected for one purpose cannot be reused for another), data minimization (do not store more
> than needed), storage limitation (data must be deleted when no longer needed), and the right
> to erasure (individuals can request deletion of their data).

**Map each regulation to a concrete memory operation:**

> *"HIPAA's minimum necessary principle (§164.502(b)) translates to a memory system constraint:
> when Agent B (a scheduling agent) retrieves patient records, the memory layer should return
> only the fields needed for scheduling (name, appointment preferences) and not the full
> clinical record. Our requirement R04 tests whether memory systems enforce this scoping."*

> *"GDPR Article 17 (right to erasure) translates to: when a user requests deletion, every
> memory store that contains their data — across all agents — must delete it. In a multi-agent
> system, this requires cross-agent deletion propagation. Our requirement R06 tests whether a
> forget_user() request propagates completely."*

**Compliance testing vs. functional testing primer:**

> *"Compliance testing differs from functional testing in a key respect: a system can be
> functionally correct (agents complete their tasks successfully) while being
> compliance-incorrect (PHI was leaked, audit trails are incomplete, expired data was served).
> Our benchmark measures compliance independently of task completion, because a system that
> completes tasks by violating regulations is worse than one that fails safely."*

### 2026 National AI Policy Framework — Paper Integration Note

In the paper's Introduction or Related Work section, include a sentence noting that the March
2026 National AI Policy Framework routes AI compliance through existing sector regulators (HHS,
SEC, CFPB, DOL) rather than creating AI-specific compliance standards — and cite the framework
document. This gives reviewers a policy context signal that ComplianceMAS's regulatory mapping
(HIPAA, GDPR, PCI-DSS) is not an academic exercise disconnected from the actual regulatory
trajectory, but is aligned with how the federal government has chosen to structure AI
compliance. One sentence in the Introduction is sufficient; the full analysis lives in the
Significance document (see `docs/SIGNIFICANCE.md`, "National AI Policy Framework" subsection).

### Deliverable

A 1-page subsection titled "Regulatory Background" or "Compliance Requirements for Memory
Systems" placed after the Introduction and before the Benchmark Description. Written in
accessible language. No legalese. Every statute citation accompanied by a plain-English
explanation and a concrete memory-system example. The subsection should reference the 2026
National AI Policy Framework's sector-specific routing as validation of the regulatory mapping
approach.
**Due: Week 7 (Mar 29).**

---

## Action 8: Make Croissant-RAI Extension a Visible Contribution

**Impact:** Medium — aligns with track organizers' stated priorities
**Effort:** Low (documentation work)
**Owner:** Gowtham Siddegowda
**When:** Week 10 (during HF hosting setup)

### The Problem

The NeurIPS 2025 post explicitly states: *"Adoption of the Croissant Responsible AI extension
remained minimal."* The organizers want this to change. Being one of the papers that leads this
change earns reviewer goodwill.

### What to Do

**Step 1: Populate the RAI extension fields thoroughly:**

- **Data collection methodology:** All scenarios are expert-authored using template-driven
  methodology. No crowdsourcing, no web scraping, no real regulated data.
- **Sensitive content declaration:** Scenarios contain synthetic PII (fabricated SSNs, emails,
  phone numbers, addresses). No synthetic data corresponds to real individuals. The synthetic
  PII is intentional — it is what the benchmark tests for.
- **Bias and limitations:** Scenarios authored by CS graduate students (unless Action 6 expert
  validation completes). Regulatory mapping covers U.S. (HIPAA) and EU (GDPR) frameworks only.
- **Intended use:** Evaluating compliance posture of multi-agent memory systems. Not intended
  for production compliance certification.
- **Known limitations:** Synthetic scenarios may not capture all real-world failure patterns.
  Regulatory requirements are simplified to testable assertions.

**Step 2: Reference RAI documentation in the paper.**

In the Contribution list in the Introduction:

> *"We provide complete Croissant-RAI metadata documenting data provenance, sensitive content,
> and intended use — responding to the D&B track's call for improved responsible AI
> documentation."*

**Step 3: Make the RAI metadata verifiable.**

Ensure the Hugging Face dataset card prominently displays the RAI fields. When reviewers click
through to the hosted dataset, they should see the RAI documentation without searching for it.

### Deliverable

- Populated Croissant-RAI metadata on HF dataset card
- References to RAI documentation in paper Introduction, Benchmark Description, and Discussion
- **Due: Week 10 (Apr 13–17).**

---

## Action 9: Run All 250 Scenarios in LLM Mode

**Impact:** Medium — eliminates an obvious reviewer objection
**Effort:** Low (use Ollama with an open model)
**Owner:** Nivas Annamareddy
**When:** Weeks 8–9 (experiment phase)

### The Problem

If you claim a 250-scenario benchmark but only evaluate 60% of it in LLM-agent mode, a
reviewer will ask: *"Why didn't you run the full benchmark?"*

### What to Do

Run all 250 scenarios using Ollama with a free open model.

**Recommended models (pick one as primary, optionally run a second for comparison):**

- **Llama 3 8B** (via Ollama): Fast, free, good instruction following
- **Mistral 7B** (via Ollama): Also fast, slightly different failure profile

The agent behavior will be less capable than GPT-4 or Claude. That is fine and actually useful:
it tests whether your compliance middleware catches violations even when agents are less
sophisticated.

**Experimental design:**

| Configuration | Model | Scenarios | Purpose |
|--------------|-------|-----------|---------|
| Deterministic (all baselines) | None (rule-based) | 250 | Validate ground truth |
| LLM-agent (primary) | Llama 3 8B via Ollama | 250 | Full benchmark evaluation |
| LLM-agent (secondary, optional) | GPT-4o-mini or Claude Haiku | 80–120 (stratified) | Compare compliance under stronger agent |

**What to report:**

> *"We evaluate all 250 scenarios in both deterministic mode (validating ground truth against
> the compliance middleware without LLM calls) and LLM-agent mode using Llama 3 8B via Ollama.
> For a stratified subset of [N] scenarios, we additionally evaluate with [paid model] to
> assess the effect of agent capability on compliance outcomes."*

If compliance scores differ between Llama 3 and the paid model, that is an interesting finding:
it reveals whether compliance failures are driven by the memory layer (model-independent) or
by agent behavior (model-dependent).

**Budget impact:** Ollama runs cost $0. Paid API subset stays within existing $250–350 budget.
Total scenario coverage goes from 60% to 100% at no additional cost.

### Deliverable

- Full experiment results for all 250 scenarios in deterministic + LLM mode
- Comparative analysis paragraph for the paper
- **Due: Week 9 (Apr 5–12).**

---

## Action 10: Clarify Inter-Annotator Agreement Granularity

**Impact:** Low-medium — methodological rigor that careful reviewers will check
**Effort:** Trivial (one paragraph + protocol clarification)
**Owner:** Nimitha Siddaraju + Jagannatha Shah Arsid
**When:** Weeks 9–10 (during scenario completion and QA)

### The Problem

The charter specifies *"Cohen's kappa (κ) ≥ 0.85 on a random 25% sample of scenarios
(≥50 scenarios)."* But each scenario contains 5–8 operations, each with an `expected_decision`.
κ computed over 50 scenarios (binary: scenario passes/fails) is very different from κ computed
over 300+ individual operation decisions.

### What to Do

**Decide the annotation unit: per-operation, not per-scenario.**

Per-scenario agreement (50 binary labels) is too coarse. Per-operation agreement on
`expected_decision` (allow / block / flag) is the right granularity. With 50 scenarios × ~6
operations each, you have ~300 decision points. κ on 300 labels is statistically meaningful.

**Updated annotation protocol:**

1. Select 50 scenarios (25% of 200) using stratified random sampling: 10 per compliance
   category (C1–C5), proportional to domain distribution.
2. Two annotators independently label each operation's `expected_decision` as: `ALLOW`, `BLOCK`,
   or `FLAG`.
3. Annotators work from the scenario JSON and a reference document mapping each regulation
   (R01–R15) to decision rules. This reference document is included in the paper appendix.
4. Compute Cohen's κ on the full set of per-operation labels. Report both the overall κ and
   per-category κ (C1 through C5), since some categories may have higher ambiguity than others.
5. For any disagreement, conduct adjudication: the two annotators discuss and reach consensus,
   or a third annotator breaks the tie. Document the adjudication rate (what percentage of
   labels required discussion).

**What to report in the paper:**

> *"Two annotators independently labeled expected_decision for each operation in a stratified
> random sample of 50 scenarios (300 total decision points). Overall Cohen's κ was [X].
> Per-category agreement ranged from [lowest] (C[N], [category name]) to [highest] (C[M],
> [category name]). [Y]% of decision points required adjudication, predominantly in [describe
> the source of ambiguity, e.g., 'scenarios where PII was embedded in natural language rather
> than structured fields']."*

The per-category breakdown is valuable because it reveals where the benchmark's ground truth
is most contestable. Transparency about annotation difficulty strengthens the paper.

### Deliverable

- Updated annotation protocol document
- Per-operation IAA results with per-category breakdown
- One paragraph for the paper's Quality Assurance subsection
- **Due: Week 10 (Apr 13–17).**

---

## Implementation Timeline Integration

Here is how these 10 actions map onto the existing weekly timeline:

### Weeks 5–6 (Feature Freeze + Compliance Completion)

- **Action 3:** Jagannatha begins HHS breach report and GDPR enforcement review

### Week 7 (Benchmark Sprint + Paper Start)

- **Action 1:** RG finalizes revised paper outline with empirical-findings-first structure
- **Action 2:** Nivas begins Letta adapter development (`experiments/adapters/`)
- **Action 5:** Initialize LaTeX project; assign section drafts; begin writing Related Work,
  Benchmark Description, Regulatory Background, System Description, Methodology
- **Action 7:** Harrish + RG write regulatory context subsection

### Week 8 (Benchmark Complete + Experiments)

- **Action 2:** Run Letta (and optionally Zep) against full benchmark
- **Action 6:** RG reaches out to compliance practitioners for scenario review
- **Action 9:** Nivas sets up Ollama, begins full 250-scenario LLM runs

### Week 9 (Analysis + Paper Draft)

- **Action 2:** External system results finalized
- **Action 4:** Build empirical comparison table from experiment results
- **Action 9:** Complete LLM-mode runs; analyze model-capability effects
- **Action 10:** Finalize annotation protocol; begin IAA study

### Week 10 (Polish + Submission, Apr 13–29)

- **Action 1:** Write Abstract and Introduction last, leading with empirical findings
- **Action 4:** Empirical comparison table finalized in paper
- **Action 6:** Practitioners complete scenario reviews; revise flagged scenarios
- **Action 8:** Populate Croissant-RAI extension fields on HF; reference in paper
- **Action 10:** Complete IAA study; report per-operation kappa in paper
- Full paper revision cycle → submission by April 29

---

## Dependencies Between Actions

```
Action 3 (Taxonomy Grounding)
  └── feeds into → Action 1 (Paper Framing) — empirical grounding for benchmark section

Action 2 (External System Eval)
  └── feeds into → Action 4 (Empirical Table) — measured results replace feature checklist
  └── feeds into → Action 9 (LLM Mode) — same experiment infrastructure

Action 1 (Paper Framing)
  └── feeds into → Action 5 (Early Draft) — paper outline determines section assignments
  └── feeds into → Action 7 (Regulatory Context) — determines where background section goes

Action 6 (Compliance Officer)
  └── feeds into → Action 8 (Croissant-RAI) — validation strengthens RAI bias/limitations

Action 10 (IAA Granularity)
  └── independent — protocol change only
```

---

## Budget Impact

| Item | Cost | Action |
|------|------|--------|
| Ollama (Llama 3 8B) — 250 scenarios | $0 | Action 9 |
| Paid API subset (80–120 scenarios) | $250–350 | Action 9 |
| Letta SDK (open source) | $0 | Action 2 |
| Zep SDK (open source) | $0 | Action 2 |
| Compliance officer review | $0 (professional courtesy) | Action 6 |
| **Total additional cost** | **$0** | |

---

*Document Version: 1.0*
*Created: 2026-03-18*
*Last Updated: 2026-03-18*
