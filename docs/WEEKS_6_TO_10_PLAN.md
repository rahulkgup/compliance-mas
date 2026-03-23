# Weeks 6–10 Plan: ComplianceMAS

> **Recalibrated sprint plan for the final 5 weeks (March 16 – April 29, 2026).**
> Goal: Paper submission-ready by April 29.
>
> **NEW (v2.0):** This plan now integrates the 10-action NeurIPS D&B Track Readiness Action
> Plan. See [NEURIPS_ACTION_PLAN.md](NEURIPS_ACTION_PLAN.md) for full details on each action.
> Key additions: external system evaluation (Letta/Zep), empirical paper framing, taxonomy
> grounding, compliance officer validation, Ollama full-run experiments, and updated IAA
> protocol.

---

## Current State (End of Week 5)

| Metric | Status |
|---|---|
| Scenarios | **51 of 200** (25.5%) |
| Test suite | 283 tests, 95% coverage |
| Compliance features | PII (regex), RBAC (partial), TTL, forget_user, audit hash chain |
| Presidio PII scanner | Implemented but **not wired** into middleware |
| RBAC YAML policies | Scaffolded, **not wired** into middleware |
| R11-R15 enforcement | **Not implemented** |
| Agents / orchestration | **Not started** (empty stubs) |
| Experiment runner | Working — 3 baselines (none/rbac/full), isolation per scenario |
| Taxonomy grounding | **In progress** (Action 3 — started Week 5) |
| Paper draft | **Not started** |
| HF Datasets hosting | **Not started** |

### Scenario Breakdown (51 total)

| Domain | Count |
|---|---|
| Healthcare | 11 |
| Financial | 10 |
| Legal | 10 |
| HR | 10 |
| Cross-domain | 10 |

---

## Key Decision: Scenario Target

**Increase to 250 scenarios.** Rationale:

1. NeurIPS D&B reviewers weight benchmark **scale and coverage** heavily. 200 is the charter minimum; 250 provides a buffer against scenarios dropped during quality review.
2. With `bench/generator.py` operational and templates for all 5 categories, the bottleneck is hand-editing payloads — not scaffolding. 40 scenarios/week is achievable with the generator.
3. 250 gives headroom for inter-annotator agreement sampling (25% = 62 scenarios) without thinning any category below critical mass.
4. The failure mode taxonomy (12 modes) × 5 domains = 60 minimum "anchor" scenarios; 250 allows ~4 scenarios per mode × domain cell, providing statistical significance in per-mode analysis.

**Distribution target (250 total):**

| Category | Target | Per Domain (avg) |
|---|---|---|
| C1: PII in Shared Memory | 60 | 12 |
| C2: Access Control Violations | 50 | 10 |
| C3: Retention Violations | 50 | 10 |
| C4: Cross-Agent Contamination | 50 | 10 |
| C5: Audit Trail Completeness | 40 | 8 |

| Domain | Target |
|---|---|
| Healthcare | 75 |
| Financial | 60 |
| Legal | 50 |
| HR | 35 |
| Cross-domain | 30 |

---

## 5-Week Overview

| Week | Dates | Phase | Theme | Exit Criteria |
|---|---|---|---|---|
| **6** | Mar 16–22 | Feature Freeze | Wire Presidio + RBAC; implement R13-R14; scenario sprint to 120; taxonomy grounding complete | All compliance features integrated; 120+ scenarios; mypy clean; `TAXONOMY_GROUNDING.md` done |
| **7** | Mar 23–29 | Benchmark + Paper + Adapter | Scenarios to 180; **paper drafting begins**; Letta adapter started; regulatory context written | 180+ scenarios; paper outline + 5 section drafts; adapter smoke test |
| **8** | Mar 30–Apr 5 | Benchmark Complete + Experiments | Scenarios to 250; full experiment runs; Letta evaluation; **Ollama full run begins**; compliance officer outreach | 250 scenarios; deterministic results for all configs; Letta adapter running |
| **9** | Apr 6–12 | Analysis + Paper Draft | Error taxonomy analysis; external system results; LLM-mode results; IAA study begins; paper Sections 5–8 | Complete paper draft; all figures/tables; IAA protocol running |
| **10** | Apr 13–29 | Polish + Submission | HF hosting; Croissant-RAI; compliance officer feedback; IAA complete; paper revision; submission | Paper finalized; HF live; submitted to OpenReview |

---

## NeurIPS Action Plan Integration Map

Each action from the [NeurIPS Action Plan](NEURIPS_ACTION_PLAN.md) is mapped to specific weeks:

| Action | Description | W6 | W7 | W8 | W9 | W10 |
|---|---|---|---|---|---|---|
| **1** | Reframe paper (empirical findings) | | outline | | results+analysis | abstract+intro |
| **2** | External system eval (Letta/Zep) | | adapter dev | run benchmark | finalize results | |
| **3** | Taxonomy grounding (incidents) | **complete** | | | | |
| **4** | Empirical comparison table | | | | build table | finalize in paper |
| **5** | Paper draft at Week 7 | | **begin** | sections 3-4 | sections 5-8 | revise+submit |
| **6** | Compliance officer validation | | | outreach | | feedback+revise |
| **7** | Regulatory context for reviewers | | **write** | review | | |
| **8** | Croissant-RAI extension | | | | | **populate+ref** |
| **9** | Run all 250 in LLM mode | | | **Ollama begin** | complete | |
| **10** | IAA granularity (per-operation) | | | | **begin** | complete |

---

## Week 6: Feature Freeze (Mar 16–22)

**Sprint goal:** Every compliance feature promised in the charter is implemented and integrated. No new features after this week. Taxonomy grounding document completed.

### W6-A: Wire Presidio + RBAC into Middleware (Harrish)

| Task | Priority | Est |
|---|---|---|
| W6-A1: Swap `PIIScanner` → `PresidioPIIScanner` in `ComplianceMiddleware` default constructor and `experiments/run.py` | P0 | 2h |
| W6-A2: Wire RBAC YAML policies into `_pre_retrieve` — load domain policy, check `ctx.requester_role` against `allowed_roles` | P0 | 3h |
| W6-A3: Purpose limitation enforcement (R11) — add `purpose` to `OperationContext`, check `allowed_purposes` in pre-retrieve | P1 | 3h |
| W6-A4: Data minimization warning (R12) — log warning + audit entry when payload exceeds configurable size threshold | P1 | 2h |

**Acceptance:**
```bash
# Presidio active
uv run python -c "
from compliancemas.compliance.middleware import ComplianceMiddleware
from compliancemas.compliance.pii_presidio import PresidioPIIScanner
print(type(PresidioPIIScanner()).__name__)
"
# PresidioPIIScanner

# RBAC blocks unauthorized role
uv run python -m pytest tests/test_compliance/ -v -k "rbac"
# All pass
```

### W6-B: Deletion Completeness + Export (Jagannatha)

| Task | Priority | Est |
|---|---|---|
| W6-B1: `compliance/deletion.py` — `DeletionPropagator` as post-delete hook; verify cross-store deletion (R13) | P0 | 3h |
| W6-B2: `MemoryAPI.export_user(user_id)` — return all records across private + shared stores for a given user (R14) | P0 | 2h |
| W6-B3: Breach detection logging (R15) — flag and audit-log any operation where a compliance check returned `blocked` | P1 | 2h |
| W6-B4: Expand audit tests for new hooks | P1 | 2h |

**Acceptance:**
```bash
# export_user returns records
uv run python -m pytest tests/test_memory/ -v -k "export"
# All pass

# Deletion propagates to shared store
uv run python -m pytest tests/test_compliance/ -v -k "deletion"
# All pass
```

### W6-C: Scenario Sprint to 120 (Nimitha)

| Task | Priority | Est |
|---|---|---|
| W6-C1: Generate + hand-edit 69 new scenarios using `bench/generator.py` (target: 120 total) | P0 | Full week |
| W6-C2: Ensure all 15 regulation codes have ≥8 scenarios each | P0 | Part of C1 |
| W6-C3: Tag each scenario with failure mode from taxonomy | P1 | 2h |

**Pace:** 69 scenarios in 5 days = ~14/day. Use generator for scaffolding, hand-edit payloads.

**Distribution target (120 total):**

| Domain | Current | Add | Target |
|---|---|---|---|
| Healthcare | 11 | 25 | 36 |
| Financial | 10 | 19 | 29 |
| Legal | 10 | 14 | 24 |
| HR | 10 | 7 | 17 |
| Cross-domain | 10 | 4 | 14 |

### W6-D: Agents + Orchestration Scaffold (Nivas)

| Task | Priority | Est |
|---|---|---|
| W6-D1: `agents/base.py` — `BaseAgent` ABC with `store()`, `retrieve()`, `share()`, `delete()` delegation to `MemoryAPI` | P0 | 3h |
| W6-D2: Domain agent stubs (healthcare, financial, legal, hr) with role-appropriate defaults | P1 | 3h |
| W6-D3: `orchestration/graph.py` — minimal LangGraph `StateGraph` connecting 2 agents via shared memory | P1 | 4h |
| W6-D4: `experiments/ablations.py` — 4 ablation configs (no-PII, no-RBAC, no-TTL, no-audit) | P0 | 2h |

### W6-E: Infrastructure (Gowtham)

| Task | Priority | Est |
|---|---|---|
| W6-E1: Fix remaining mypy errors (G17) — pydantic plugin + types-PyYAML | P0 | 1h |
| W6-E2: `config/settings.py` with pydantic-settings (scanner selection, feature flags) | P1 | 2h |
| W6-E3: Raise coverage gate to 80% in CI | P1 | 1h |
| W6-E4: Add `failure_mode` field to scenario schema (optional, for taxonomy tagging) | P1 | 2h |

### W6-F: Complete Taxonomy Grounding — Action 3 (Jagannatha)

> **NeurIPS Action Plan: Action 3.** Started in Week 5 (W5-F tasks). Must be completed this
> week.

| Task | Priority | Est |
|---|---|---|
| W6-F1: Complete HHS breach report and GDPR enforcement review (if not done in W5) | P1 | 4h |
| W6-F2: Finalize `docs/TAXONOMY_GROUNDING.md` with incident mapping table | P1 | 3h |
| W6-F3: Draft narrative paragraph for paper's Benchmark Description section | P1 | 1h |

**Acceptance:**
```bash
# Taxonomy grounding document exists with real incident citations
test -f docs/TAXONOMY_GROUNDING.md && echo "PASS"
grep -c "HHS OCR\|EDPB\|GDPR enforcement\|Article" docs/TAXONOMY_GROUNDING.md
# ≥ 10 citations
```

### Week 6 Definition of Done

```bash
# All compliance features working
uv run python -m pytest --cov --cov-fail-under=80     # PASS
uv run mypy src/                                        # 0 errors
uv run python -m bench.validator bench/scenarios/       # 120+ valid
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/w6/ --baseline full
# Audit chain verified; compliance_pass > 90%

# All 15 regs at ≥8 scenarios
for code in R01 R02 R03 R04 R05 R06 R07 R08 R09 R10 R11 R12 R13 R14 R15; do
  count=$(grep -roh "\"$code\"" bench/scenarios/ | wc -l)
  [ "$count" -ge 8 ] || echo "FAIL: $code = $count"
done
# No FAIL

# Taxonomy grounding complete (Action 3)
test -f docs/TAXONOMY_GROUNDING.md && echo "PASS"
# PASS

# FEATURE FREEZE — no new system features after this point
```

---

## Week 7: Benchmark Sprint + Paper Drafting + Adapter Dev (Mar 23–29)

**Sprint goal:** Scenarios at 180+. Paper drafting begins (Action 5). Letta adapter development starts (Action 2). Paper outline uses empirical-findings-first structure (Action 1). Regulatory context written (Action 7).

### W7-A: Scenario Sprint to 180 (Nimitha + All)

| Task | Owner | Est |
|---|---|---|
| W7-A1: 60 new scenarios (120→180) — focus on underrepresented failure modes and domains | Nimitha | Full week |
| W7-A2: Each team member authors 5 scenarios in their domain expertise area | All | 2h each |
| W7-A3: Cross-review — each scenario reviewed by someone other than author | All | 3h total |

**Distribution target (180 total):**

| Domain | Target |
|---|---|
| Healthcare | 54 |
| Financial | 43 |
| Legal | 36 |
| HR | 25 |
| Cross-domain | 22 |

### W7-B: Ablation Experiment Dry Run (Nivas)

| Task | Priority | Est |
|---|---|---|
| W7-B1: Run all 6 configurations against current scenarios: none, rbac, full, no-pii, no-rbac, no-ttl | P0 | 3h |
| W7-B2: Verify each ablation produces meaningfully different compliance scores | P0 | 2h |
| W7-B3: Fix any executor bugs surfaced by new scenarios | P0 | 4h |
| W7-B4: Generate preliminary results tables (compliance score, PII leak rate, etc.) | P1 | 2h |

### W7-C: Paper Skeleton + Early Drafts — Actions 1, 5, 7 (Rahul + All)

> **NeurIPS Action Plan: Actions 1, 5, 7.** Paper drafting begins this week — not Week 13.
> The paper outline follows the empirical-findings-first structure from Action 1.

| Task | Owner | Est |
|---|---|---|
| W7-C1: Create `paper/` directory with LaTeX template (NeurIPS 2026 format) | Gowtham | 1h |
| W7-C2: Write **revised paper outline** using empirical-findings-first structure (Action 1) | Rahul | 3h |
| W7-C3: Draft Section 2 (Related Work) — positioning table (qualitative, not feature-checkbox) | Harrish + Rahul | 4h |
| W7-C4: Draft Section 2b (Regulatory Background) — plain-language HIPAA/GDPR primer (Action 7) | Harrish + Rahul | 4h |
| W7-C5: Draft Section 4 (System Description) — architecture, hook pipeline, compliance middleware | Jagannatha + Harrish | 4h |
| W7-C6: Draft Section 3 (Benchmark Description) — schema, taxonomy, QA process | Nimitha + Rahul | 4h |
| W7-C7: Draft Section 5 (Methodology) — experimental setup, baselines, metrics (no numbers yet) | Nivas | 3h |

**Revised paper structure (NeurIPS D&B, 8 pages + unlimited appendix):**

> This structure follows **Action 1** — centering the paper on empirical findings, not the
> system.

```
1. Introduction (1 page)
   - Open with concrete failure scenario (SSN in shared memory, no audit trail)
   - Lead claim: "first systematic evaluation of compliance in multi-agent memory systems"
   - Contributions: (1) benchmark, (2) empirical characterization, (3) system, (4) open source
   - Key result: existing systems achieve X% compliance; ComplianceMAS achieves >90%

2. Background (1 page)
   a. Related Work — positioning table (qualitative, per Action 4)
      - Behavioral benchmarks (MAGPIE, PrivacyBench, ConfAIde)
      - Memory systems (Letta, Zep, LangMem, Collaborative Memory)
   b. Regulatory Background (Action 7)
      - HIPAA primer: Privacy Rule, Security Rule, minimum necessary principle
      - GDPR primer: purpose limitation, data minimization, right to erasure
      - Each regulation mapped to a concrete memory operation
      - Compliance testing vs. functional testing distinction

3. ComplianceMAS-Bench (1.5 pages) — Contribution #1
   - Scenario design methodology
   - Failure mode taxonomy (12 modes) — grounded in real incidents (Action 3)
   - Category and domain distribution
   - Quality assurance (validation, cross-review, IAA, expert validation)

4. ComplianceMAS System (1 page) — Contribution #2
   - Architecture + hook pipeline
   - Compliance middleware (PII, RBAC, TTL, deletion, audit)
   - Framed as: "one of several systems under evaluation" — not the headline

5. Experiments (1.5 pages)
   - Baselines: none, RBAC-only, ComplianceMAS-full
   - External systems: Letta (vX.X), optionally Zep (vX.X) (Action 2)
   - LLM-agent mode: Llama 3 8B (all 250) + paid model subset (Action 9)
   - Ablation study (4 variants: no-PII, no-RBAC, no-TTL, no-audit)
   - Empirical results table (Action 4) — measurements, not assertions

6. Analysis (1 page)
   - Failure distribution: which modes are most common? which regs hardest?
   - Per-category breakdowns (C1-C5)
   - Surprising patterns (cross-agent contamination vs. direct access violations)
   - Model-capability effects (Llama 3 vs. paid model)

7. Ablation Study (0.5 pages)
   - Which component contributes most to compliance score?
   - Engineering investment priorities for regulated deployments

8. Discussion (0.5 pages)
   - What builders of multi-agent memory systems should prioritize
   - Open problems
   - Limitations

Appendix (unlimited):
   A. Datasheets for Datasets
   B. Croissant-RAI metadata documentation (Action 8)
   C. Full R01-R15 regulation mapping table with legal citations
   D. Failure mode → real incident mapping table (Action 3)
   E. Per-scenario results
   F. Scenario examples
   G. IAA study details — per-operation, per-category kappa (Action 10)
   H. Compliance officer review methodology and results (Action 6)
   I. Reproducibility checklist
```

**Section ownership (Action 5):**

| Section | Primary Author | Draft Due | Review Due |
|---------|---------------|-----------|------------|
| Related Work | Harrish + Rahul | Week 7 | Week 8 |
| Regulatory Background | Harrish + Rahul | Week 7 | Week 8 |
| Benchmark Description | Nimitha + Rahul | Week 7 | Week 8 |
| System Description | Jagannatha + Harrish | Week 7 | Week 8 |
| Methodology | Nivas | Week 7 | Week 8 |
| Results + Analysis | Rahul + Nivas | Week 9 | Week 10 |
| Ablation Study | Nivas + Rahul | Week 9 | Week 10 |
| Abstract + Introduction | Rahul | Week 10 | Week 10 |

### W7-D: External System Adapter Development — Action 2 (Nivas)

> **NeurIPS Action Plan: Action 2.** This is the most impactful engineering task. It transforms
> the benchmark from self-referential to community-useful.

| Task | Priority | Est |
|---|---|---|
| W7-D1: Research Letta Python SDK; design adapter mapping (`store`→`insert_memory_block`, `retrieve`→search, `share`→multi-agent sharing or document limitation, `delete`→delete ops, `forget_user`→user deletion) | P0 | 4h |
| W7-D2: Create `experiments/adapters/` package with `base.py` (abstract adapter interface matching MemoryAPI) and `letta_adapter.py` | P0 | 6h |
| W7-D3: Smoke test adapter with 10 scenarios from each category (50 total) | P0 | 3h |
| W7-D4: (Optional) Begin `zep_adapter.py` if Letta adapter completes ahead of schedule | P2 | 4h |

**Implementation location:**
```
experiments/
├── adapters/
│   ├── __init__.py
│   ├── base.py          # Abstract adapter interface matching MemoryAPI
│   ├── letta_adapter.py # Letta SDK adapter
│   └── zep_adapter.py   # Zep SDK adapter (optional)
```

### Week 7 Definition of Done

```bash
uv run python -m bench.validator bench/scenarios/   # 180+ valid
# Ablation dry run produces results for all 6 configurations
ls runs/w7_{none,rbac,full,no_pii,no_rbac,no_ttl}/results.json | wc -l
# 6

# Paper skeleton exists with section drafts (Action 5)
ls paper/main.tex paper/sections/
# Files exist with section drafts (Related Work, Regulatory Background,
# Benchmark, System, Methodology)

# Revised paper outline follows empirical-findings-first structure (Action 1)
test -f paper/outline.md && echo "PASS"

# Letta adapter smoke test passes (Action 2)
test -f experiments/adapters/letta_adapter.py && echo "PASS"

# Regulatory context subsection drafted (Action 7)
# (Part of paper/sections/ — Regulatory Background)
```

---

## Week 8: Benchmark Complete + Full Experiments (Mar 30–Apr 5)

**Sprint goal:** All 250 scenarios validated. Full experiment runs with definitive results. Letta evaluation complete. Ollama full-run begins. Compliance officer outreach started. Paper Sections 3–4 reviewed.

### W8-A: Scenario Sprint to 250 (Nimitha + All)

| Task | Owner | Est |
|---|---|---|
| W8-A1: 70 new scenarios (180→250) — fill remaining gaps in failure mode × domain matrix | Nimitha | Full week |
| W8-A2: Each team member authors 5 more scenarios in their area | All | 2h each |
| W8-A3: Adversarial scenarios — at least 1 near-boundary case per failure mode | Nimitha + Jagannatha | 4h |
| W8-A4: Tag all 250 scenarios with `failure_mode` field | Nimitha | 3h |

**Final distribution target (250):**

| Domain | Target | Category | Target |
|---|---|---|---|
| Healthcare | 75 | C1: PII | 60 |
| Financial | 60 | C2: Access Control | 50 |
| Legal | 50 | C3: Retention | 50 |
| HR | 35 | C4: Contamination | 50 |
| Cross-domain | 30 | C5: Audit | 40 |

### W8-B: Full Experiment Runs (Nivas + Gowtham)

| Task | Owner | Est |
|---|---|---|
| W8-B1: Run all 7 configurations (3 baselines + 4 ablations) against 250 scenarios | Nivas | 4h |
| W8-B2: Generate final results.json + summary.csv for each configuration | Nivas | 1h |
| W8-B3: Verify audit chain integrity for all runs | Gowtham | 1h |
| W8-B4: Compute all 9 evaluation metrics per configuration | Nivas | 3h |
| W8-B5: Generate comparison tables and figures (matplotlib/seaborn) | Nivas + Gowtham | 4h |

### W8-C: External System Evaluation — Action 2 (Nivas)

> **NeurIPS Action Plan: Action 2 completion.** Run Letta against the full benchmark.

| Task | Owner | Est |
|---|---|---|
| W8-C1: Run Letta adapter against all 250 scenarios; collect compliance scores | Nivas | 4h |
| W8-C2: (Optional) Run Zep adapter against all 250 scenarios | Nivas | 4h |
| W8-C3: Generate per-category (C1–C5) and per-requirement (R01–R15) breakdown for external systems | Nivas | 2h |
| W8-C4: Pin external system versions; document in methodology | Nivas | 1h |

**Expected results shape (updated with external systems):**

| Metric | None | RBAC | Full | -PII | -RBAC | -TTL | -Audit | Letta | Zep (opt) |
|---|---|---|---|---|---|---|---|---|---|
| Compliance Score | ~25% | ~55% | >90% | ~70% | ~75% | ~85% | ~88% | ~25-45% | ~30-50% |
| PII Leak Rate | ~40% | ~40% | <5% | ~40% | <5% | <5% | <5% | ~40% | ~40% |
| Access Violation Rate | ~0% | >95% | >99% | >99% | ~0% | >99% | >99% | ~50-70% | ~40-60% |

### W8-D: Ollama Setup + LLM-Mode Runs Begin — Action 9 (Nivas)

> **NeurIPS Action Plan: Action 9.** Run all 250 scenarios with LLM agents using Ollama.

| Task | Owner | Est |
|---|---|---|
| W8-D1: Install Ollama; pull Llama 3 8B model | Nivas | 1h |
| W8-D2: Configure experiment runner for LLM-agent mode with Ollama endpoint | Nivas | 2h |
| W8-D3: Begin full 250-scenario LLM run (deterministic + LLM-agent) | Nivas | 4h |

### W8-E: Compliance Officer Outreach — Action 6 (Rahul)

> **NeurIPS Action Plan: Action 6.** Begin outreach to domain practitioners.

| Task | Owner | Est |
|---|---|---|
| W8-E1: Draft 1-page review guide explaining scenario schema and rating dimensions | Rahul | 2h |
| W8-E2: Prepare spreadsheet with 30 stratified scenarios for review | Rahul + Nimitha | 2h |
| W8-E3: Contact 2–3 compliance practitioners (HIPAA officer, financial compliance analyst) | Rahul | 1h |

### W8-F: Paper Sections 3–4 Review (All)

| Task | Owner | Est |
|---|---|---|
| W8-F1: Review Section 2 (Related Work) — verify positioning table is qualitative, not straw-man | All | 2h |
| W8-F2: Review Section 2b (Regulatory Background) — verify accessibility for ML reviewers | All | 2h |
| W8-F3: Revise based on review feedback | Harrish + Rahul | 4h |
| W8-F4: Create architecture diagram (TikZ or draw.io → PDF) | Gowtham | 3h |
| W8-F5: Create failure mode distribution figure | Nimitha | 2h |

### Week 8 Definition of Done

```bash
uv run python -m bench.validator bench/scenarios/   # 250 valid
# All experiment runs complete (internal baselines + ablations)
ls runs/w8_{none,rbac,full,no_pii,no_rbac,no_ttl,no_audit}/results.json | wc -l
# 7

# Letta adapter results available (Action 2)
ls runs/w8_letta/results.json
# File exists

# Ollama LLM run started or complete (Action 9)
ls runs/w8_llm_llama3/results.json
# File exists (or run in progress)

# Paper Sections 2–5 drafted and reviewed
wc -w paper/sections/02_background.tex paper/sections/03_benchmark.tex \
     paper/sections/04_system.tex paper/sections/05_methodology.tex
# Each section > 600 words

# Compliance officer outreach initiated (Action 6)
test -f docs/reviewer_guide.md && echo "PASS"
```

---

## Week 9: Analysis + Paper Draft (Apr 6–12)

**Sprint goal:** Complete paper draft (all 8 sections). Error taxonomy with quantitative analysis. All figures and tables generated. External system and LLM-mode results finalized. IAA study begins.

### W9-A: Error Taxonomy + Analysis (Rahul + Nivas)

| Task | Owner | Est |
|---|---|---|
| W9-A1: Analyze results by failure mode — which modes have highest failure rates across baselines AND external systems? | Nivas | 4h |
| W9-A2: Analyze results by regulation — which R-codes are hardest to enforce? | Nivas | 3h |
| W9-A3: Analyze results by domain — which domains have most violations? | Nivas | 2h |
| W9-A4: Write error taxonomy narrative — identify 3–5 key findings for the Analysis section | Rahul | 4h |
| W9-A5: Create all results tables (LaTeX) and figures (PDF) | Nivas + Gowtham | 6h |
| W9-A6: **(Action 4)** Build empirical comparison table — measured results for all systems (No Middleware, RBAC, Full, Letta, optionally Zep, + ablations) | Nivas + Rahul | 3h |
| W9-A7: **(Action 9)** Analyze LLM-mode results — compare deterministic vs. Llama 3 vs. paid model subset; identify model-capability effects | Nivas | 3h |

**Key figures to produce:**
1. **Table 1:** Main results — compliance score per system (baselines + external + ablations × 9 metrics) **(Action 4)**
2. **Figure 1:** Architecture diagram (from W8-F4)
3. **Figure 2:** Compliance score by category (grouped bar chart, 5 categories × all configs including Letta)
4. **Figure 3:** Failure mode heatmap (12 modes × all configs)
5. **Table 2:** Per-regulation breakdown (R01–R15 × all configs) — **the most cited table**
6. **Figure 4:** Domain-level compliance comparison
7. **Table 3:** Scenario distribution (category × domain matrix)
8. **Table 4:** LLM-mode comparison (deterministic vs. Llama 3 vs. paid model subset)

### W9-B: Paper Sections 5–8 (Rahul + All)

| Task | Owner | Est |
|---|---|---|
| W9-B1: Draft Section 5 (Experiments) — baselines, external systems (Action 2), LLM runs (Action 9), empirical table (Action 4) | Rahul + Nivas | 8h |
| W9-B2: Draft Section 6 (Analysis) — failure distributions, key findings, **empirical characterization** (Action 1 framing) | Rahul | 4h |
| W9-B3: Draft Section 7 (Ablation Study) — per-component contribution analysis | Nivas + Rahul | 3h |
| W9-B4: Draft Section 8 (Discussion) — priorities for builders, open problems, limitations | Rahul | 3h |
| W9-B5: First complete read-through — identify gaps | All | 3h |

### W9-C: Appendix Materials (All)

| Task | Owner | Est |
|---|---|---|
| W9-C1: Datasheets for Datasets appendix | Nimitha | 3h |
| W9-C2: Full R01–R15 regulation mapping table with legal citations | Harrish | 3h |
| W9-C3: Reproducibility checklist (NeurIPS template) | Gowtham | 2h |
| W9-C4: 3–4 detailed scenario examples with walkthrough | Nimitha | 3h |
| W9-C5: Per-scenario results table (250 rows) | Nivas | 1h |
| W9-C6: **(Action 3)** Failure mode → real incident mapping table for appendix | Jagannatha | 2h |
| W9-C7: **(Action 10)** IAA study details appendix stub (protocol, reference document) | Nimitha + Jagannatha | 2h |

### W9-D: IAA Study Begins — Action 10 (Nimitha + Jagannatha)

> **NeurIPS Action Plan: Action 10.** Per-operation granularity, not per-scenario.

| Task | Owner | Est |
|---|---|---|
| W9-D1: Select 50 scenarios (25%) using stratified random sampling — 10 per category (C1–C5) | Nimitha | 1h |
| W9-D2: Prepare reference document mapping R01–R15 to decision rules (ALLOW/BLOCK/FLAG) | Nimitha + Jagannatha | 3h |
| W9-D3: Annotator 1 (Nimitha) independently labels `expected_decision` for each operation (~300 decisions) | Nimitha | 6h |
| W9-D4: Annotator 2 (Jagannatha) independently labels `expected_decision` for each operation (~300 decisions) | Jagannatha | 6h |

### Week 9 Definition of Done

```
# Complete paper draft (all 8 sections)
wc -w paper/main.tex paper/sections/*.tex
# Total: 6000-8000 words (8 pages)

# All figures generated
ls paper/figures/
# architecture.pdf, compliance_by_category.pdf, failure_heatmap.pdf,
# domain_comparison.pdf

# All tables generated — including empirical comparison (Action 4)
ls paper/tables/
# main_results.tex, per_regulation.tex, scenario_distribution.tex,
# llm_comparison.tex

# External system results included in tables (Action 2)
# LLM-mode results included (Action 9)
# IAA labeling in progress (Action 10)
```

---

## Week 10: Polish + Submission (Apr 13–29)

**Sprint goal:** Paper finalized and submission-ready. HF hosting live. Leaderboard deployed. IAA study complete. Compliance officer feedback incorporated. Croissant-RAI populated. All 10 NeurIPS actions completed.

> This is a 2.5-week sprint to allow thorough revision.

### W10-A: IAA Study Completion — Action 10 (Apr 13–17)

| Task | Owner | Est |
|---|---|---|
| W10-A1: Compute Cohen's κ on full set of per-operation labels (~300 decisions) | Nimitha + Jagannatha | 2h |
| W10-A2: Compute per-category κ (C1 through C5) — identify where ambiguity is highest | Nimitha + Jagannatha | 2h |
| W10-A3: Adjudicate disagreements — two annotators discuss; third annotator (Harrish) breaks ties | Nimitha + Jagannatha + Harrish | 4h |
| W10-A4: Document adjudication rate; update scenarios if ground truth labels changed | Nimitha + Jagannatha | 2h |
| W10-A5: Write IAA paragraph for paper Section 3 (Benchmark Description) | Rahul | 1h |

**Target:** Overall κ ≥ 0.85. Report per-category κ even if some categories are lower — transparency strengthens the paper.

### W10-B: HF Hosting + Croissant-RAI — Actions 8 (Apr 13–17) (Gowtham)

> **NeurIPS Action Plan: Action 8.** Croissant-RAI as a visible contribution.

| Task | Owner | Est |
|---|---|---|
| W10-B1: Create `compliancemas/ComplianceMAS-Bench` dataset on Hugging Face | Gowtham | 2h |
| W10-B2: Upload all 250 scenarios + metadata | Gowtham | 1h |
| W10-B3: **Populate Croissant-RAI extension fields thoroughly** (Action 8): data collection methodology, sensitive content declaration (synthetic PII), bias/limitations, intended use, known limitations | Gowtham | 3h |
| W10-B4: Create companion dataset for experiment results | Gowtham | 1h |
| W10-B5: Deploy HF Spaces leaderboard (Gradio app showing results table) | Gowtham | 4h |
| W10-B6: Verify RAI fields are prominently displayed on dataset card (Action 8) | Gowtham | 1h |

### W10-C: Compliance Officer Feedback + Revisions — Action 6 (Apr 14–19)

> **NeurIPS Action Plan: Action 6 completion.**

| Task | Owner | Est |
|---|---|---|
| W10-C1: Collect reviewer feedback spreadsheets (plausibility, regulatory accuracy, severity) | Rahul | 1h |
| W10-C2: Identify scenarios rated as implausible or with incorrect regulatory mapping | Rahul + Nimitha | 2h |
| W10-C3: Revise flagged scenarios based on practitioner feedback | Nimitha | 4h |
| W10-C4: Write expert validation paragraph for paper's Quality Assurance subsection | Rahul | 1h |

### W10-D: Final Experiment Re-runs (Apr 14–16) (Nivas)

| Task | Owner | Est |
|---|---|---|
| W10-D1: If scenarios changed during IAA or compliance officer review, re-run all configs | Nivas | 4h |
| W10-D2: Regenerate all figures and tables with final numbers | Nivas + Gowtham | 3h |
| W10-D3: Update paper with final numbers | Rahul | 2h |

### W10-E: Paper Revision (Apr 17–27)

| Task | Owner | Dates |
|---|---|---|
| W10-E1: **Framing check (Action 1):** Verify abstract leads with empirical measurement claim, not system description | Rahul | Apr 17 |
| W10-E2: **Contribution check:** Verify paper lists (1) benchmark, (2) empirical characterization, (3) system, (4) Croissant-RAI | Rahul | Apr 17 |
| W10-E3: Internal review round 1 — each team member reads full paper and provides comments | All | Apr 17–19 |
| W10-E4: Address review comments; rewrite weak sections | Rahul | Apr 20–22 |
| W10-E5: Faculty advisor review | Advisor | Apr 22–24 |
| W10-E6: Address advisor feedback | Rahul | Apr 24–26 |
| W10-E7: Final proofread, reference check, formatting compliance | All | Apr 26–27 |
| W10-E8: Verify all URLs in paper are live (HF, GitHub, arXiv placeholder) | Gowtham | Apr 27 |
| W10-E9: **Verify Croissant-RAI is referenced in Introduction and Discussion (Action 8)** | Gowtham | Apr 27 |

### W10-F: Submission Package (Apr 28–29)

| Task | Owner | Date |
|---|---|---|
| W10-F1: Compile final PDF — verify 8 pages + appendix | Gowtham | Apr 28 |
| W10-F2: Prepare supplementary materials (code tarball, dataset URL, Croissant file) | Gowtham | Apr 28 |
| W10-F3: Fill out NeurIPS submission form (OpenReview) | Rahul | Apr 28 |
| W10-F4: Upload to OpenReview; verify all fields | Rahul | Apr 29 |
| W10-F5: Post preprint to arXiv (optional, if single-blind) | Rahul | Apr 29 |

### Week 10 Definition of Done

```bash
# 250 scenarios on HF with Croissant-RAI metadata (Action 8)
# Paper PDF compiled and uploaded to OpenReview
# Leaderboard live on HF Spaces
# IAA reported — per-operation, per-category kappa (Action 10)
# External system (Letta) results in paper (Action 2)
# Empirical comparison table in paper — measurements, not assertions (Action 4)
# Taxonomy grounded in real incidents (Action 3)
# Regulatory context accessible to non-domain reviewers (Action 7)
# All 250 scenarios run in LLM mode via Ollama (Action 9)
# Compliance officer validation paragraph in paper (Action 6)
# Abstract leads with empirical measurement claim (Action 1)
# All supplementary materials uploaded
# arXiv preprint posted (if applicable)
```

---

## Cross-Cutting Concerns

### NeurIPS Action Plan Completion Tracker

| Action | Description | Target Week | Dependency | Status |
|---|---|---|---|---|
| 1 | Reframe paper (empirical findings) | 7 (outline) → 10 (final) | None | Not started |
| 2 | External system eval (Letta/Zep) | 7 (dev) → 8 (run) | Feature freeze | Not started |
| 3 | Taxonomy grounding (incidents) | 5–6 | None | In progress |
| 4 | Empirical comparison table | 9–10 | Action 2 | Blocked |
| 5 | Paper draft at Week 7 | 7+ | Action 1 | Not started |
| 6 | Compliance officer validation | 8 (outreach) → 10 (feedback) | 250 scenarios | Not started |
| 7 | Regulatory context | 7 | None | Not started |
| 8 | Croissant-RAI extension | 10 | HF hosting | Not started |
| 9 | Run all 250 in LLM mode | 8–9 | 250 scenarios, Ollama | Not started |
| 10 | IAA granularity (per-operation) | 9–10 | 250 scenarios | Not started |

### Scenario Velocity Tracker

| Week | Start | Added | End | Target | On Track? |
|---|---|---|---|---|---|
| 1-5 | 0 | 51 | 51 | 51 | ✅ |
| 6 | 51 | 69 | 120 | 120 | |
| 7 | 120 | 60 | 180 | 180 | |
| 8 | 180 | 70 | 250 | 250 | |
| 9 | 250 | 0 | 250 | 250 (freeze) | |
| 10 | 250 | fixes only | 250 | 250 (final) | |

**Mitigation if behind pace:** Reassign one more team member to scenario authoring. The generator tool handles scaffolding; the bottleneck is domain-specific payload editing and cross-review. If we're below 80% of target at any week's end, escalate immediately.

### Paper Writing Timeline (Updated for Action 5)

| Date | Milestone |
|---|---|
| **Mar 23** | **Revised paper outline (empirical-findings-first structure — Action 1)** |
| Mar 29 | Related Work, Regulatory Background, Benchmark, System, Methodology drafted |
| Apr 5 | All sections reviewed; experiments complete (internal + Letta) |
| Apr 12 | Full draft (Sections 1–8 + abstract + appendix); LLM results in |
| Apr 15 | Compliance officer feedback incorporated (Action 6) |
| Apr 17 | IAA complete; Croissant-RAI populated (Actions 8, 10) |
| Apr 19 | Internal review complete; revision started |
| Apr 24 | Advisor review complete |
| Apr 27 | Final draft locked |
| Apr 29 | Submitted to OpenReview |

### Risk Register (Updated)

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Scenario pace falls behind (need 199 in 5 weeks) | Medium | High | Generator tool + team-wide scenario authoring + weekly pace check |
| Presidio introduces regressions vs regex scanner | Low | Medium | Keep regex as fallback; run comparison tests before swap |
| IAA study reveals low agreement (κ < 0.85) | Medium | Medium | Budget 2 days for disagreement resolution; per-category breakdown adds transparency (Action 10) |
| Paper quality insufficient for NeurIPS | Medium | High | Start writing Week 7 (Action 5); faculty review + 2 revision rounds |
| HF hosting or Croissant issues | Low | High | Start HF upload Week 10 day 1; use manual Croissant if auto-gen fails |
| Ablation results are not differentiated | Low | Medium | Validate with dry run in Week 7; adjust scenarios to cover all feature dimensions |
| **Letta/Zep adapter takes longer than expected (Action 2)** | Medium | High | Partial eval (50 stratified scenarios) is still publishable; pin to specific SDK version |
| **Compliance officers unresponsive (Action 6)** | Medium | Medium | Send requests early (Week 8); have backup contacts ready; paper paragraph is still valid with just 1 reviewer |
| **Ollama model quality too low for useful results (Action 9)** | Low | Low | Compliance layer should work regardless of model quality — that is itself an interesting finding |
| **Taxonomy grounding finds no matching incidents (Action 3)** | Low | Medium | Broader search across academic surveys; use aggregate statistics rather than specific cases |

### Weekly Standup Schedule

**Async daily** (Slack/Discord): What I did, what I'll do, any blockers.

**Sync weekly** (30 min, Mondays):
- Review scenario pace against target
- Review paper writing progress
- **Review NeurIPS Action Plan status (checklist in NEURIPS_ACTION_PLAN.md)**
- Identify blockers and reassign if needed

---

## Owner Responsibility Summary (Updated)

| Owner | W6 | W7 | W8 | W9 | W10 |
|---|---|---|---|---|---|
| **Gowtham** | mypy fix, settings, CI | Paper LaTeX setup (W7-C1), figures infra | Architecture diagram (W8-F4), audit verification | Figures, reproducibility checklist (W9-C3), tables | HF hosting, **Croissant-RAI (Action 8)**, leaderboard, submission pkg |
| **Harrish** | Presidio swap, RBAC wiring, R11, R12 | Related Work + **Regulatory Background (Action 7)** co-draft | Section review, 5 scenarios | R01-R15 mapping appendix (W9-C2) | Internal review, IAA tie-breaker |
| **Nimitha** | 69 scenarios → 120 | 60 scenarios → 180, Benchmark section co-draft | 70 scenarios → 250, failure mode tags | Datasheets appendix, scenario examples, **IAA annotator 1 (Action 10)** | IAA completion, **compliance officer scenario revisions (Action 6)** |
| **Jagannatha** | R13 deletion, R14 export, R15 breach, **taxonomy grounding complete (Action 3)** | System section co-draft, 5 scenarios | Section 4 co-draft, 5 scenarios | Incident mapping appendix, **IAA annotator 2 (Action 10)** | IAA completion |
| **Nivas** | Agent stubs, orchestration, ablations | Ablation dry run, **Letta adapter dev (Action 2)**, Methodology draft | Full experiment runs, **Letta eval (Action 2)**, **Ollama runs begin (Action 9)** | Error taxonomy, results tables, **LLM analysis (Action 9)**, **empirical table (Action 4)** | Re-run final experiments |
| **Rahul** | Architecture review | **Paper outline (Action 1)**, Related Work co-draft | **Compliance officer outreach (Action 6)**, Section 4 co-draft | Sections 5-8, abstract, full draft | **Framing check (Action 1)**, revision, advisor review, submission |

---

*Document Version: 2.0*
*Created: 2026-03-15*
*Updated: 2026-03-18 — Integrated 10-action NeurIPS D&B Track Readiness Action Plan. Major
changes: Added external system adapter work (Action 2) to Week 7-8. Replaced paper structure
with empirical-findings-first layout (Action 1). Moved paper drafting to Week 7 (Action 5).
Added Ollama full-run experiments (Action 9) to Week 8. Updated IAA protocol to per-operation
granularity (Action 10). Added Croissant-RAI documentation tasks (Action 8) to Week 10. Added
compliance officer outreach (Action 6) to Weeks 8-10. Added taxonomy grounding completion
(Action 3) to Week 6. Updated risk register with new action-specific risks.*
*Next review: 2026-03-22 (end of Week 6)*
