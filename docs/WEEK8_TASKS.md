# Week 8 Tasks: Benchmark Complete + Full Experiments (Mar 30 – Apr 5, 2026)

> **Sprint goal:** All 250 scenarios validated. Full experiment runs with definitive results.
> Letta evaluation complete. Ollama full-run begins. Compliance officer outreach started.
> Paper Sections 3–4 reviewed and revised.
>
> **NeurIPS submission deadline: April 29, 2026.**

---

## Week 7 Review — Completion Status

### What Was Planned vs. Delivered

| W7 Task | Status | Notes |
|---|---|---|
| **W7-A: Scenarios to 180** | PARTIAL — 201 delivered | Exceeded 180 target (201 total), but distribution skews: Healthcare 64, Financial 47, Legal 38, HR 28, Cross-domain 24. Healthcare is on track; Financial, Legal, HR, Cross-domain need more to reach 250 targets. |
| **W7-B: Ablation dry run (6 configs)** | GAP — No run artifacts | `experiments/ablations.py` exists but no evidence of actual runs (no `runs/w7_*` directories). Preliminary results tables not generated. |
| **W7-C1: LaTeX template** | DONE | `paper/main.tex` + NeurIPS style file + 8 section files in `paper/sections/` |
| **W7-C2: Revised paper outline** | GAP — No `paper/outline.md` | No empirical-findings-first outline document found. Paper structure exists in LaTeX but the explicit outline file called for in DoD is missing. |
| **W7-C3: Related Work (Section 2)** | PARTIAL | `02_background.tex` exists at 159 words — very thin, needs substantial expansion |
| **W7-C4: Regulatory Background** | PARTIAL | Included in `02_background.tex`, but at 159 words total the section is a skeleton |
| **W7-C5: System Description (Section 4)** | PARTIAL | `04_system.tex` at 118 words — stub only |
| **W7-C6: Benchmark Description (Section 3)** | PARTIAL | `03_benchmark.tex` at 246 words — has structure but needs 2-3x expansion |
| **W7-C7: Methodology (Section 5)** | PARTIAL | `05_experiments.tex` at 270 words — best of the drafts but still thin |
| **W7-D: Letta adapter** | DONE | `experiments/adapters/letta_adapter.py` + `base.py` created; smoke test file exists |
| **G18 fix: PII scanner blind spots** | DONE | PII scanner now scans tags and purpose fields |
| **G19 fix: Non-detectable PII in scenarios** | DONE | Scenarios overhauled with real PII patterns |
| **G23 fix: Coverage gate** | DONE | Raised to 80% |

### Identified Gaps Carried Into Week 8

| Gap | Severity | Description |
|---|---|---|
| **G25** | HIGH | **Ablation runs never executed.** `experiments/ablations.py` exists but no run output. Week 8 must produce all 7 configuration runs. |
| **G26** | HIGH | **Paper sections are stubs, not drafts.** Total across 5 sections = 830 words. Week 7 DoD required 5 section drafts. Each needs 400-600+ words to be a real draft. |
| **G27** | MEDIUM | **No paper outline document.** The empirical-findings-first outline (Action 1) was not written as a standalone `paper/outline.md`. Structure exists only implicitly in LaTeX files. |
| **G28** | MEDIUM | **Scenario count at 201 vs 250 target.** Need 49 more scenarios. Distribution gaps: Financial needs +13, Legal needs +12, HR needs +7, Cross-domain needs +6, Healthcare needs +11. |
| **G29** | LOW | **Duplicate section files in `paper/sections/`.** Both numbered (`01_introduction.tex`) and unnumbered (`introduction.tex`) versions exist. Needs cleanup to avoid confusion. |
| **G30** | MEDIUM | **No `runs/` output at all.** The gitignored `runs/` directory has no experiment outputs. Full deterministic runs have never been captured as artifacts. |

---

## Week 8 Tasks

### W8-A: Scenario Sprint to 250 (Nimitha + All)

**Current: 201. Target: 250. Need: 49 new scenarios.**

| Task | Owner | Priority | Est |
|---|---|---|---|
| W8-A1: Generate + hand-edit 49 new scenarios to reach 250, filling domain/category gaps per distribution table below | Nimitha | P0 | Full week |
| W8-A2: Each team member authors 5 scenarios in their domain expertise area (25 total) | All | P0 | 2h each |
| W8-A3: Add at least 1 adversarial near-boundary scenario per failure mode (12 total) | Nimitha + Jagannatha | P1 | 4h |
| W8-A4: Tag ALL 250 scenarios with `failure_mode` field from taxonomy | Nimitha | P1 | 3h |
| W8-A5: Validate all 250 pass `bench.validator` | Nimitha | P0 | 1h |

**Distribution gap analysis (current → target):**

| Domain | Current | Target | Need |
|---|---|---|---|
| Healthcare | 64 | 75 | +11 |
| Financial | 47 | 60 | +13 |
| Legal | 38 | 50 | +12 |
| HR | 28 | 35 | +7 |
| Cross-domain | 24 | 30 | +6 |
| **Total** | **201** | **250** | **+49** |

**Category targets (verify coverage across all 250):**

| Category | Target |
|---|---|
| C1: PII in Shared Memory | 60 |
| C2: Access Control Violations | 50 |
| C3: Retention Violations | 50 |
| C4: Cross-Agent Contamination | 50 |
| C5: Audit Trail Completeness | 40 |

### W8-B: Full Experiment Runs — All Configurations (Nivas + Gowtham)

> Addresses **G25** and **G30** — no experiment outputs exist from Week 7.

| Task | Owner | Priority | Est |
|---|---|---|---|
| W8-B1: Run all 3 baseline configurations (none, rbac, full) against current 201+ scenarios | Nivas | P0 | 3h |
| W8-B2: Run all 4 ablation configurations (no-pii, no-rbac, no-ttl, no-audit) against current scenarios | Nivas | P0 | 3h |
| W8-B3: Verify audit chain integrity for ALL runs (`AuditLogger.verify()` returns True) | Gowtham | P0 | 1h |
| W8-B4: Generate `results.json` + `summary.csv` for each of 7 configurations | Nivas | P0 | 1h |
| W8-B5: Compute all evaluation metrics per configuration: compliance score, PII leak rate, access violation rate, retention violation rate, audit completeness, false positive rate, false negative rate, precision, recall | Nivas | P1 | 3h |
| W8-B6: Generate comparison tables (LaTeX-ready) and preliminary figures (matplotlib/seaborn) | Nivas + Gowtham | P1 | 4h |
| W8-B7: Re-run all 7 configs once scenarios reach 250 (final definitive run) | Nivas | P0 | 4h |

**Acceptance:**
```bash
# All 7 configuration runs complete
ls runs/w8_{none,rbac,full,no_pii,no_rbac,no_ttl,no_audit}/results.json | wc -l
# 7

# Audit chain verified for each run
for d in runs/w8_*/; do
  echo "$d: $(uv run python -c "
from compliancemas.audit.logger import AuditLogger
from pathlib import Path
logger = AuditLogger(Path('${d}audit.jsonl'), Path('${d}audit.db'))
print(logger.verify())
")"
done
# All True
```

### W8-C: External System Evaluation — Letta (Nivas)

> **NeurIPS Action 2 completion.** Transforms benchmark from self-referential to community-useful.

| Task | Owner | Priority | Est |
|---|---|---|---|
| W8-C1: Run Letta adapter against all 250 scenarios; collect compliance scores | Nivas | P0 | 4h |
| W8-C2: (Optional) Begin `zep_adapter.py` if Letta results are ahead of schedule | Nivas | P2 | 4h |
| W8-C3: Generate per-category (C1-C5) and per-requirement (R01-R15) breakdown for Letta | Nivas | P1 | 2h |
| W8-C4: Pin Letta SDK version; document in methodology section | Nivas | P1 | 1h |

**Acceptance:**
```bash
ls runs/w8_letta/results.json
# File exists with per-scenario results
```

### W8-D: Ollama Setup + LLM-Mode Runs — Action 9 (Nivas)

> **NeurIPS Action 9.** Running scenarios with actual LLM agents is critical for empirical claims.

| Task | Owner | Priority | Est |
|---|---|---|---|
| W8-D1: Install Ollama; pull Llama 3.1 8B model; verify endpoint | Nivas | P0 | 1h |
| W8-D2: Configure experiment runner for LLM-agent mode (integrate with `litellm` Ollama provider) | Nivas | P0 | 2h |
| W8-D3: Run pilot LLM-agent experiment with 20 scenarios (4 per domain) to validate pipeline | Nivas | P0 | 2h |
| W8-D4: Begin full 250-scenario LLM run (may extend into Week 9) | Nivas | P1 | 4h+ |

**Acceptance:**
```bash
# Ollama running
ollama list | grep llama3
# Pilot run produces output
ls runs/w8_llm_pilot/results.json
```

### W8-E: Paper Section Expansion + Review (All)

> Addresses **G26** — current paper sections are stubs. This week's goal is real drafts with
> substance, not just headings.

| Task | Owner | Priority | Est |
|---|---|---|---|
| W8-E1: Expand Section 2a (Related Work) to 600+ words — positioning table comparing behavioral benchmarks (MAGPIE, PrivacyBench, ConfAIde) and memory systems (Letta, Zep, LangMem) qualitatively, NOT as a straw-man feature checklist | Harrish + Rahul | P0 | 4h |
| W8-E2: Expand Section 2b (Regulatory Background) to 500+ words — plain-language HIPAA/GDPR primer with each regulation mapped to a concrete memory operation | Harrish + Rahul | P0 | 4h |
| W8-E3: Expand Section 3 (Benchmark Description) to 800+ words — scenario design methodology, failure mode taxonomy grounded in incidents (Action 3), category/domain distribution, QA process | Nimitha + Rahul | P0 | 4h |
| W8-E4: Expand Section 4 (System Description) to 600+ words — architecture diagram reference, hook pipeline, compliance middleware, framed as "one system under evaluation" | Jagannatha + Harrish | P0 | 4h |
| W8-E5: Expand Section 5 (Methodology) to 600+ words — experimental setup, all baselines, external systems, metrics definitions (no final numbers yet, use placeholders) | Nivas | P1 | 3h |
| W8-E6: Peer review of Sections 2-5 — each section reviewed by someone who didn't write it | All | P1 | 3h |
| W8-E7: Revise sections based on peer review feedback | Primary authors | P1 | 4h |
| W8-E8: Create architecture diagram (TikZ or draw.io → PDF) for Section 4 | Gowtham | P1 | 3h |
| W8-E9: Create failure mode distribution figure for Section 3 | Nimitha | P1 | 2h |

**Acceptance:**
```bash
# Each section has real content
for f in paper/sections/02_background.tex paper/sections/03_benchmark.tex \
         paper/sections/04_system.tex paper/sections/05_experiments.tex; do
  words=$(wc -w < "$f")
  echo "$f: $words words"
done
# Each section > 500 words
```

### W8-F: Compliance Officer Outreach — Action 6 (Rahul)

> **NeurIPS Action 6.** Expert validation strengthens the benchmark's credibility significantly.

| Task | Owner | Priority | Est |
|---|---|---|---|
| W8-F1: Draft 1-page review guide explaining scenario schema and rating dimensions (plausibility, regulatory accuracy, severity) | Rahul | P1 | 2h |
| W8-F2: Prepare spreadsheet with 30 stratified scenarios for review (6 per domain, balanced across categories) | Rahul + Nimitha | P1 | 2h |
| W8-F3: Contact 2-3 compliance practitioners (HIPAA privacy officer, financial compliance analyst, GDPR DPO) | Rahul | P1 | 1h |
| W8-F4: Send review packages; set deadline for Week 10 feedback | Rahul | P1 | 1h |

**Acceptance:**
```bash
test -f docs/reviewer_guide.md && echo "PASS"
# PASS
```

### W8-G: Infrastructure Cleanup (Gowtham)

> Addresses **G27** and **G29** — housekeeping items from Week 7.

| Task | Owner | Priority | Est |
|---|---|---|---|
| W8-G1: Create `paper/outline.md` — empirical-findings-first paper outline per Action 1 structure | Gowtham + Rahul | P1 | 1h |
| W8-G2: Clean up duplicate section files in `paper/sections/` — keep only numbered versions, remove unnumbered duplicates | Gowtham | P1 | 30m |
| W8-G3: Verify CI passes on main: `ruff check`, `mypy src/`, `pytest --cov --cov-fail-under=80`, `bench.validator` | Gowtham | P0 | 1h |
| W8-G4: Ensure `bench/generator.py` can target specific domain/category gaps for the final 49 scenarios | Gowtham | P1 | 2h |

### W8-H: External System Evaluation — Letta/LangMem Comparative (Nivas + Jagannatha) [P0]

> **Critical for NeurIPS credibility.** Without this, the paper is self-referential. With external
> system evaluation, you have a comparative result that reveals how different architectural choices
> produce different compliance failure patterns.
>
> **Target finding:** "System X fails on PII leakage through share operations at rate Y, while
> System Z fails primarily on retention violations." That's a result a reviewer can cite.

| Task | Owner | Priority | Est |
|---|---|---|---|
| W8-H1: Select 50–80 representative scenarios (stratified across all 5 categories and 5 domains) for external evaluation | Nivas + Nimitha | P0 | 2h |
| W8-H2: Run Letta adapter against selected 50–80 scenarios using Ollama locally; capture per-operation decisions | Nivas | P0 | 4h |
| W8-H3: Implement `experiments/adapters/langmem_adapter.py` — LangMem adapter following `base.py` interface | Nivas | P0 | 4h |
| W8-H4: Run LangMem adapter against same 50–80 scenarios using Ollama locally; capture per-operation decisions | Nivas | P0 | 4h |
| W8-H5: Compute per-category (C1–C5) failure rate breakdown for each external system | Jagannatha | P0 | 3h |
| W8-H6: Produce comparative failure distribution table: ComplianceMAS vs Letta vs LangMem, broken down by failure mode (PII leak via share, retention violation, access control bypass, etc.) | Nivas + Jagannatha | P0 | 3h |
| W8-H7: Pin SDK versions for both Letta and LangMem; document in methodology section | Nivas | P1 | 1h |

**Acceptance:**
```bash
# Both external system runs complete
ls runs/w8_letta_external/results.json runs/w8_langmem/results.json
# Both files exist

# Comparative failure distribution table generated
test -f runs/w8_comparative/failure_distribution.csv && echo "PASS"
# PASS
```

### W8-I: RBAC Wiring into Experiment Runner (Jagannatha + Nivas) [P1]

> **Prerequisite for valid results.** Without real RBAC enforcement, Baseline B (`rbac`) and full
> ComplianceMAS results are invalid because RBAC is stubbed. Every downstream result — ablation
> tables, comparison figures, paper claims — depends on this being real.

| Task | Owner | Priority | Est |
|---|---|---|---|
| W8-I1: Wire RBAC policy engine (`compliance/rbac.py`) into `ComplianceMiddleware._pre_retrieve` and `_pre_share` hooks with real policy file lookups | Jagannatha | P1 | 4h |
| W8-I2: Verify RBAC YAML policies exist for all 4 domains (`config/policies/{healthcare,financial,legal,hr}.yml`) and cover scenario agent roles | Jagannatha | P1 | 2h |
| W8-I3: Update `experiments/run.py` baseline `rbac` mode to use real RBAC enforcement (remove stub/passthrough) | Nivas | P1 | 2h |
| W8-I4: Add unit tests for RBAC enforcement in `tests/test_compliance/` — at least: role-allowed, role-denied, missing-role, cross-domain access | Jagannatha | P1 | 3h |
| W8-I5: Re-run Baseline B (`rbac`) and full (`full`) configurations with real RBAC; compare results against stubbed runs to quantify impact | Nivas | P1 | 2h |

**Acceptance:**
```bash
# RBAC unit tests pass
uv run pytest tests/test_compliance/ -k rbac -v
# All pass

# Baseline B (rbac) run produces different results from Baseline A (none)
diff <(jq '.summary.compliance_score' runs/w8_none/results.json) \
     <(jq '.summary.compliance_score' runs/w8_rbac/results.json)
# Files differ (RBAC is actually enforcing)
```

### W8-J: Hugging Face Hosting + Croissant Metadata (Gowtham + Nimitha) [P1]

> **Mechanical but mandatory for NeurIPS D&B Track.** Scenarios, RBAC policies, and evaluation
> harness need to be packaged on HF with valid Croissant JSON-LD. The Datasheets for Datasets
> PDF is also required as supplementary material.

| Task | Owner | Priority | Est |
|---|---|---|---|
| W8-J1: Create HF dataset repository `compliancemas/ComplianceMAS-Bench`; upload all validated scenarios as a versioned dataset split | Gowtham | P1 | 3h |
| W8-J2: Upload RBAC policy YAML files and evaluation harness (`bench/` + `experiments/`) as supplementary artifacts | Gowtham | P1 | 2h |
| W8-J3: Write valid Croissant JSON-LD metadata file describing dataset structure, fields, licensing, and provenance | Gowtham | P1 | 4h |
| W8-J4: Validate Croissant JSON-LD against the Croissant schema validator | Gowtham | P1 | 1h |
| W8-J5: Draft Datasheets for Datasets PDF covering: motivation, composition, collection process, preprocessing, distribution, maintenance | Nimitha + Rahul | P1 | 4h |
| W8-J6: Upload Datasheets PDF as supplementary material on HF repo | Gowtham | P1 | 30m |

**Acceptance:**
```bash
# Croissant metadata validates
python -c "
import json
from pathlib import Path
croissant = json.loads(Path('hf_upload/croissant.json').read_text())
assert croissant.get('@type') == 'sc:Dataset', 'Invalid Croissant type'
print('Croissant metadata valid')
"

# Datasheets PDF exists
test -f docs/datasheets_for_datasets.pdf && echo "PASS"
# PASS
```

### W8-K: Authority Boundary Scenarios (Nimitha + Jagannatha) [P2]

> **Scoped-down version of C6 (Authority Boundary Violations).** Instead of 15–20 new scenarios
> of a novel category type — a scope risk when you also need to stabilize 200+ scenarios and
> get them on HF — add 5–8 authority boundary scenarios as a **sub-category of C2 (Access
> Control)**. Document the distinction between "system blocks unauthorized access" (existing C2)
> and "agent attempts unauthorized action" (authority boundary) as a failure mode taxonomy
> insight. Flag the full C6 category as future work in the paper.

| Task | Owner | Priority | Est |
|---|---|---|---|
| W8-K1: Author 5–8 authority boundary scenarios as C2 sub-category — agents attempting operations beyond their role (e.g., billing agent modifying clinical records, junior analyst accessing restricted financial data) | Nimitha | P2 | 4h |
| W8-K2: Add `failure_mode: "authority_boundary"` tag to distinguish from standard access control violations | Nimitha | P2 | 1h |
| W8-K3: Document failure mode taxonomy distinction in `docs/TAXONOMY_GROUNDING.md`: "system blocks unauthorized access" vs "agent attempts unauthorized action" | Jagannatha | P2 | 2h |
| W8-K4: Validate new scenarios pass `bench.validator` and integrate into experiment runs | Nimitha | P2 | 1h |
| W8-K5: Draft a "Future Work" paragraph for the paper flagging full C6 (Authority Boundary Violations) as a standalone category for future benchmark expansion | Jagannatha + Rahul | P2 | 1h |

**Acceptance:**
```bash
# Authority boundary scenarios exist and validate
uv run python -m bench.validator bench/scenarios/ --verbose 2>&1 | grep -i authority
# At least 5 authority boundary scenarios validated

# Taxonomy document updated
grep -c "authority_boundary" docs/TAXONOMY_GROUNDING.md
# > 0
```

---

## Week 8 Definition of Done

```bash
# 250 scenarios validated
uv run python -m bench.validator bench/scenarios/
# 250 valid, 0 invalid

# All 7 internal configuration runs complete
ls runs/w8_{none,rbac,full,no_pii,no_rbac,no_ttl,no_audit}/results.json | wc -l
# 7

# Letta adapter results available (Action 2)
ls runs/w8_letta/results.json
# File exists

# Ollama LLM run started or pilot complete (Action 9)
ls runs/w8_llm_pilot/results.json
# File exists

# Paper Sections 2-5 are real drafts (not stubs)
for f in paper/sections/0{2,3,4,5}_*.tex; do
  words=$(wc -w < "$f")
  [ "$words" -ge 500 ] || echo "FAIL: $f only $words words"
done
# No FAIL

# Architecture diagram exists
test -f paper/figures/architecture.pdf && echo "PASS"

# Compliance officer outreach initiated (Action 6)
test -f docs/reviewer_guide.md && echo "PASS"

# CI green
uv run pytest --cov --cov-fail-under=80
uv run mypy src/
uv run ruff check src/ tests/ bench/

# Audit chain integrity for all runs
# All verified True

# [P0] External system evaluation — comparative failure distribution
ls runs/w8_letta_external/results.json runs/w8_langmem/results.json
# Both files exist
test -f runs/w8_comparative/failure_distribution.csv && echo "PASS"
# PASS

# [P1] RBAC wired into experiment runner (not stubbed)
uv run pytest tests/test_compliance/ -k rbac -v
# All pass

# [P1] HF hosting with Croissant metadata
test -f hf_upload/croissant.json && echo "PASS"
test -f docs/datasheets_for_datasets.pdf && echo "PASS"

# [P2] Authority boundary scenarios (5-8 as C2 sub-category)
uv run python -m bench.validator bench/scenarios/ --verbose 2>&1 | grep -i authority
# At least 5 validated
```

---

## Risk Register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Letta SDK breaking changes or missing APIs | Medium | High | Adapter uses `base.py` abstraction; can stub unsupported ops with documented "not supported" results |
| Ollama LLM runs take too long for 250 scenarios | Medium | Medium | Prioritize pilot run (20 scenarios); full run can extend into Week 9 per plan |
| Paper sections still thin after this week | Medium | High | Assign dedicated writing days (not coding + writing); use paper_drafts/ markdown as intermediate step |
| Scenario quality issues in new batch of 49 | Low | Medium | Cross-review (W8-A3 adversarial check); validator catches structural issues |
| Compliance officers don't respond in time | High | Medium | Their feedback is for Week 10 revision — outreach this week gives 2+ weeks response time |
| LangMem adapter integration issues or missing APIs | Medium | High | Follow same `base.py` abstraction as Letta; stub unsupported ops with "not supported" results |
| RBAC wiring breaks existing passing scenarios | Medium | High | Run full test suite before and after; compare results to quantify RBAC impact vs regression |
| Croissant schema evolves or validator rejects metadata | Low | Medium | Pin Croissant schema version; use official validator early |
| Authority boundary scenarios blur with existing C2 access control | Low | Low | Clear taxonomy documentation distinguishes "system blocks" vs "agent attempts"; reviewer can verify |

---

## NeurIPS Action Plan Status After Week 8

| Action | Description | Target Status End of W8 |
|---|---|---|
| **1** | Reframe paper (empirical findings) | Outline written; sections structured empirical-first |
| **2** | External system eval (Letta/LangMem) | Letta + LangMem run against 50–80 scenarios; comparative failure distribution table produced |
| **3** | Taxonomy grounding (incidents) | Complete (done Week 6) |
| **4** | Empirical comparison table | Preliminary data available from 7 internal configs + Letta |
| **5** | Paper draft at Week 7 | Sections 2-5 drafted and peer-reviewed |
| **6** | Compliance officer validation | Outreach initiated; review packages sent |
| **7** | Regulatory context for reviewers | Section 2b drafted and reviewed |
| **8** | Croissant-RAI extension + HF hosting | HF dataset repo created; Croissant JSON-LD validated; Datasheets PDF drafted |
| **9** | Run all 250 in LLM mode | Ollama configured; pilot complete; full run started |
| **10** | IAA granularity (per-operation) | Not started (Week 9) |
