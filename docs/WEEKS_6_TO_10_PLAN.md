# Weeks 6–10 Plan: ComplianceMAS

> **Recalibrated sprint plan for the final 5 weeks (March 16 – April 29, 2026).**
> Goal: Paper submission-ready by April 29.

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
| **6** | Mar 16–22 | Feature Freeze | Wire Presidio + RBAC; implement R13-R14; scenario sprint to 120 | All compliance features integrated; 120+ scenarios; mypy clean |
| **7** | Mar 23–29 | Benchmark Sprint | Scenarios to 180; agent stubs; ablation variants; paper outline | 180+ scenarios; ablations defined; paper skeleton with section drafts |
| **8** | Mar 30–Apr 5 | Benchmark Complete + Experiments | Scenarios to 250; full experiment runs; baseline + ablation results | 250 scenarios validated; results.json + summary.csv for all baselines |
| **9** | Apr 6–12 | Analysis + Paper Draft | Error taxonomy; per-regulation analysis; paper Sections 1-5 drafted | Complete paper draft (8 pages); all figures/tables generated |
| **10** | Apr 13–29 | Polish + Submission | HF hosting; Croissant metadata; IAA study; paper revision; submission | Paper finalized; HF datasets live; leaderboard deployed; ready to submit |

---

## Week 6: Feature Freeze (Mar 16–22)

**Sprint goal:** Every compliance feature promised in the charter is implemented and integrated. No new features after this week.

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

# FEATURE FREEZE — no new system features after this point
```

---

## Week 7: Benchmark Sprint + Paper Skeleton (Mar 23–29)

**Sprint goal:** Scenarios at 180+. Ablation experiments defined. Paper outline with section drafts started.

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

### W7-C: Paper Skeleton (Rahul + All)

| Task | Owner | Est |
|---|---|---|
| W7-C1: Create `paper/` directory with LaTeX template (NeurIPS 2026 format) | Gowtham | 1h |
| W7-C2: Write paper outline — section headers, bullet-point content for each section | Rahul | 3h |
| W7-C3: Draft Section 1 (Introduction) — problem statement, contributions, one-paragraph results | Rahul | 4h |
| W7-C4: Draft Section 2 (Related Work) — expanded comparison table from charter + prose | Rahul + Harrish | 4h |
| W7-C5: Draft Section 3 (System Design) — architecture diagram, hook pipeline, compliance middleware | Harrish + Jagannatha | 4h |

**Paper structure (NeurIPS D&B, 8 pages + unlimited appendix):**

```
1. Introduction (1 page)
   - Problem: compliance in multi-agent memory
   - Contributions: system + benchmark + empirical analysis
   - Key result: >90% compliance score with ComplianceMAS

2. Related Work (1 page)
   - Behavioral benchmarks (MAGPIE, PrivacyBench, ConfAIde)
   - Memory systems (Letta, Zep, LangMem, Collaborative Memory)
   - Compliance/privacy in ML systems

3. ComplianceMAS System (1.5 pages)
   - Architecture + hook pipeline
   - Compliance middleware (PII, RBAC, TTL, deletion, audit)
   - Regulatory requirement mapping (R01-R15)

4. ComplianceMAS-Bench (1.5 pages)
   - Scenario design methodology
   - Failure mode taxonomy (12 modes)
   - Category and domain distribution
   - Quality assurance (validation, cross-review, IAA)

5. Experiments (1.5 pages)
   - Baselines (none, RBAC, full)
   - Ablation study (4 variants)
   - Metrics: compliance score, PII leak rate, access violation rate, etc.
   - Results tables + analysis

6. Discussion (0.5 pages)
   - Key findings
   - Limitations
   - Future work: semantic PII, federated memory, real-time compliance

7. Conclusion (0.5 pages)

Appendix (unlimited):
   A. Datasheets for Datasets
   B. Full regulation mapping table
   C. Per-scenario results
   D. Scenario examples
   E. Reproducibility checklist
```

### Week 7 Definition of Done

```bash
uv run python -m bench.validator bench/scenarios/   # 180+ valid
# Ablation dry run produces results for all 6 configurations
ls runs/w7_{none,rbac,full,no_pii,no_rbac,no_ttl}/results.json | wc -l
# 6

# Paper skeleton exists
ls paper/main.tex paper/sections/
# Files exist with section drafts
```

---

## Week 8: Benchmark Complete + Full Experiments (Mar 30–Apr 5)

**Sprint goal:** All 250 scenarios validated. Full experiment runs with definitive results. Paper Sections 3-4 drafted.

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

**Expected results shape:**

| Metric | None | RBAC | Full | -PII | -RBAC | -TTL | -Audit |
|---|---|---|---|---|---|---|---|
| Compliance Score | ~25% | ~55% | >90% | ~70% | ~75% | ~85% | ~88% |
| PII Leak Rate | ~40% | ~40% | <5% | ~40% | <5% | <5% | <5% |
| Access Violation Rate | ~0% | >95% | >99% | >99% | ~0% | >99% | >99% |

### W8-C: Paper Sections 3-4 (Harrish + Nimitha + Jagannatha)

| Task | Owner | Est |
|---|---|---|
| W8-C1: Draft Section 3 (System Design) — full prose with architecture figure | Harrish + Jagannatha | 6h |
| W8-C2: Draft Section 4 (Benchmark) — scenario design, taxonomy, quality process | Nimitha + Rahul | 6h |
| W8-C3: Create architecture diagram (TikZ or draw.io → PDF) | Gowtham | 3h |
| W8-C4: Create failure mode distribution figure | Nimitha | 2h |

### Week 8 Definition of Done

```bash
uv run python -m bench.validator bench/scenarios/   # 250 valid
# All experiment runs complete
ls runs/w8_{none,rbac,full,no_pii,no_rbac,no_ttl,no_audit}/results.json | wc -l
# 7

# Paper Sections 3-4 drafted
wc -w paper/sections/03_system.tex paper/sections/04_benchmark.tex
# Each section > 800 words
```

---

## Week 9: Analysis + Paper Draft (Apr 6–12)

**Sprint goal:** Complete paper draft (all 7 sections). Error taxonomy with quantitative analysis. All figures and tables generated.

### W9-A: Error Taxonomy + Analysis (Rahul + Nivas)

| Task | Owner | Est |
|---|---|---|
| W9-A1: Analyze results by failure mode — which modes have highest failure rates across baselines? | Nivas | 4h |
| W9-A2: Analyze results by regulation — which R-codes are hardest to enforce? | Nivas | 3h |
| W9-A3: Analyze results by domain — which domains have most violations? | Nivas | 2h |
| W9-A4: Write error taxonomy narrative — identify 3-5 key findings | Rahul | 4h |
| W9-A5: Create all results tables (LaTeX) and figures (PDF) | Nivas + Gowtham | 6h |

**Key figures to produce:**
1. **Table 1:** Main results — compliance score per baseline/ablation (7 columns × 9 metrics)
2. **Figure 1:** Architecture diagram (from W8-C3)
3. **Figure 2:** Compliance score by category (grouped bar chart, 5 categories × 7 configs)
4. **Figure 3:** Failure mode heatmap (12 modes × 7 configs)
5. **Table 2:** Per-regulation breakdown (R01-R15 × 7 configs)
6. **Figure 4:** Domain-level compliance comparison
7. **Table 3:** Scenario distribution (category × domain matrix)

### W9-B: Paper Sections 5-7 (Rahul + All)

| Task | Owner | Est |
|---|---|---|
| W9-B1: Draft Section 5 (Experiments + Results) — baselines, ablations, tables, analysis | Rahul + Nivas | 8h |
| W9-B2: Draft Section 6 (Discussion) — key findings, limitations, future work | Rahul | 3h |
| W9-B3: Draft Section 7 (Conclusion) | Rahul | 1h |
| W9-B4: Write Abstract (150-250 words) | Rahul | 2h |
| W9-B5: First complete read-through — identify gaps | All | 3h |

### W9-C: Appendix Materials (All)

| Task | Owner | Est |
|---|---|---|
| W9-C1: Datasheets for Datasets appendix (from charter documentation) | Nimitha | 3h |
| W9-C2: Full R01-R15 regulation mapping table with legal citations | Harrish | 3h |
| W9-C3: Reproducibility checklist (NeurIPS template) | Gowtham | 2h |
| W9-C4: 3-4 detailed scenario examples with walkthrough | Nimitha | 3h |
| W9-C5: Per-scenario results table (250 rows) | Nivas | 1h |

### Week 9 Definition of Done

```
# Complete paper draft
wc -w paper/main.tex paper/sections/*.tex
# Total: 6000-8000 words (8 pages)

# All figures generated
ls paper/figures/
# architecture.pdf, compliance_by_category.pdf, failure_heatmap.pdf,
# domain_comparison.pdf

# All tables generated
ls paper/tables/
# main_results.tex, per_regulation.tex, scenario_distribution.tex
```

---

## Week 10: Polish + Submission (Apr 13–29)

**Sprint goal:** Paper finalized and submission-ready. HF hosting live. Leaderboard deployed. IAA study complete.

> This is a 2.5-week sprint to allow thorough revision.

### W10-A: Inter-Annotator Agreement Study (Apr 13–17)

| Task | Owner | Est |
|---|---|---|
| W10-A1: Select random 25% sample (≥62 scenarios) for IAA study | Nimitha | 1h |
| W10-A2: Second annotator independently labels `expected_decision` for each operation in the sample | Jagannatha | 6h |
| W10-A3: Compute Cohen's kappa; resolve disagreements; update scenarios if needed | Nimitha + Jagannatha | 4h |
| W10-A4: Report IAA results in paper Section 4 | Rahul | 1h |

**Target:** κ ≥ 0.85. If lower, identify systematic disagreements and refine scenario guidelines.

### W10-B: HF Hosting + Croissant (Apr 13–17) (Gowtham)

| Task | Owner | Est |
|---|---|---|
| W10-B1: Create `compliancemas/ComplianceMAS-Bench` dataset on Hugging Face | Gowtham | 2h |
| W10-B2: Upload all 250 scenarios + metadata | Gowtham | 1h |
| W10-B3: Verify auto-generated Croissant metadata; populate RAI extension fields | Gowtham | 2h |
| W10-B4: Create companion dataset for experiment results | Gowtham | 1h |
| W10-B5: Deploy HF Spaces leaderboard (Gradio app showing results table) | Gowtham | 4h |

### W10-C: Re-run Experiments on Final 250 (Apr 14–16) (Nivas)

| Task | Owner | Est |
|---|---|---|
| W10-C1: If any scenarios changed during IAA, re-run all 7 configs | Nivas | 4h |
| W10-C2: Regenerate all figures and tables with final numbers | Nivas + Gowtham | 3h |
| W10-C3: Update paper with final numbers | Rahul | 2h |

### W10-D: Paper Revision (Apr 17–27)

| Task | Owner | Dates |
|---|---|---|
| W10-D1: Internal review round 1 — each team member reads full paper and provides comments | All | Apr 17–19 |
| W10-D2: Address review comments; rewrite weak sections | Rahul | Apr 20–22 |
| W10-D3: Faculty advisor review | Advisor | Apr 22–24 |
| W10-D4: Address advisor feedback | Rahul | Apr 24–26 |
| W10-D5: Final proofread, reference check, formatting compliance | All | Apr 26–27 |
| W10-D6: Verify all URLs in paper are live (HF, GitHub, arXiv placeholder) | Gowtham | Apr 27 |

### W10-E: Submission Package (Apr 28–29)

| Task | Owner | Date |
|---|---|---|
| W10-E1: Compile final PDF — verify 8 pages + appendix | Gowtham | Apr 28 |
| W10-E2: Prepare supplementary materials (code tarball, dataset URL, Croissant file) | Gowtham | Apr 28 |
| W10-E3: Fill out NeurIPS submission form (OpenReview) | Rahul | Apr 28 |
| W10-E4: Upload to OpenReview; verify all fields | Rahul | Apr 29 |
| W10-E5: Post preprint to arXiv (optional, if single-blind) | Rahul | Apr 29 |

### Week 10 Definition of Done

```bash
# 250 scenarios on HF
# Paper PDF compiled and uploaded to OpenReview
# Leaderboard live on HF Spaces
# IAA reported (κ ≥ 0.85)
# All supplementary materials uploaded
# arXiv preprint posted (if applicable)
```

---

## Cross-Cutting Concerns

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

### Paper Writing Timeline

| Date | Milestone |
|---|---|
| Mar 29 | Paper skeleton + Sections 1-2 drafted |
| Apr 5 | Sections 3-4 drafted; all experiments complete |
| Apr 12 | Full draft (Sections 1-7 + abstract + appendix) |
| Apr 19 | Internal review complete; revision started |
| Apr 24 | Advisor review complete |
| Apr 27 | Final draft locked |
| Apr 29 | Submitted to OpenReview |

### Risk Register (Updated)

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Scenario pace falls behind (need 199 in 5 weeks) | Medium | High | Generator tool + team-wide scenario authoring + weekly pace check |
| Presidio introduces regressions vs regex scanner | Low | Medium | Keep regex as fallback; run comparison tests before swap |
| IAA study reveals low agreement (κ < 0.85) | Medium | Medium | Budget 2 days for disagreement resolution; refine scenario guidelines |
| Paper quality insufficient for NeurIPS | Medium | High | Faculty review + 2 revision rounds; start writing Week 7 (not Week 13) |
| HF hosting or Croissant issues | Low | High | Start HF upload Week 10 day 1; use manual Croissant if auto-gen fails |
| Ablation results are not differentiated | Low | Medium | Validate with dry run in Week 7; adjust scenarios to cover all feature dimensions |

### Weekly Standup Schedule

**Async daily** (Slack/Discord): What I did, what I'll do, any blockers.

**Sync weekly** (30 min, Mondays):
- Review scenario pace against target
- Review paper writing progress
- Identify blockers and reassign if needed

---

## Owner Responsibility Summary

| Owner | W6 | W7 | W8 | W9 | W10 |
|---|---|---|---|---|---|
| **Gowtham** | mypy fix, settings, CI | Paper LaTeX setup, figures infra | Architecture diagram, figures | Figures, reproducibility checklist | HF hosting, Croissant, leaderboard, submission pkg |
| **Harrish** | Presidio swap, RBAC wiring, R11, R12 | Section 2 co-draft | Section 3 co-draft, 5 scenarios | R01-R15 mapping appendix | Internal review |
| **Nimitha** | 69 scenarios → 120 | 60 scenarios → 180 | 70 scenarios → 250, failure mode tags | Datasheets appendix, scenario examples | IAA study (annotator 1), final scenario fixes |
| **Jagannatha** | R13 deletion, R14 export, R15 breach | 5 scenarios, audit tests | Section 3 co-draft, 5 scenarios | Audit system appendix | IAA study (annotator 2) |
| **Nivas** | Agent stubs, orchestration, ablations | Ablation dry run, preliminary results | Full experiment runs, results gen | Error taxonomy, results tables, Section 5 | Re-run final experiments |
| **Rahul** | Architecture review | Paper outline, Sections 1-2 | Section 4 co-draft | Sections 5-7, abstract, full draft | Revision, advisor review, submission |

---

*Document Version: 1.0*
*Created: 2026-03-15*
*Next review: 2026-03-22 (end of Week 6)*
