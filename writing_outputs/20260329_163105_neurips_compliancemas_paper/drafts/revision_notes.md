# Revision Notes

## Version 4 Changes (2026-04-02 — NeurIPS 9-page version)

**Complete restructuring for NeurIPS 9-page content limit (+ unlimited refs/appendix).**

### Structure: 17 pages → 11 pages (7.5 content + 1.5 refs + 2 appendix)
- **Content: 7.5 pages** (within 9-page limit, room for float adjustments)
- **References: 1.5 pages** (unlimited, doesn't count)
- **Appendix: 2 pages** (unlimited, doesn't count)

### Sections restructured (11 → 7 main sections)
1. Introduction (1.2p) — tightened, added regulatory context paragraph
2. **Background (NEW, 0.8p)** — concise HIPAA/GDPR primer with summary table (was full 1.5p section in v3, now compressed)
3. Related Work (0.7p) — comparison table + 2 prose paragraphs
4. ComplianceMAS-Bench (2.0p) — merged taxonomy, QA/IAA, added scenario walkthrough
5. System Overview (0.5p) — architecture diagram + 2 paragraphs, details → appendix
6. Experiments & Results (2.0p) — results table with per-category rows, 2 figures, ablation, per-category analysis
7. Discussion & Conclusion (1.0p) — merged, expanded with concurrent work paragraph

### Figures: 7 → 4 (kept the most impactful)
- Fig 1: Domain×category stacked bar (benchmark overview)
- Fig 2: Architecture diagram (system understanding)
- Fig 3: Baseline comparison grouped bar (key result)
- Fig 4: Ablation horizontal bar (component contribution)
- CUT: regulatory coverage bar, per-category bar, eval pipeline flowchart

### Tables: 8 → 5
- Table 1: Requirement summary by category (NEW, compact)
- Table 2: Comparison with related benchmarks
- Table 3: Category×domain distribution
- Table 4: Main results + per-category breakdown (MERGED)
- Table 5: Failure-mode taxonomy (compact)
- CUT: R01-R15 full table (→ appendix), IAA table (inlined as κ=0.89), separate category table

### Key additions
- Scenario walkthrough (s001) — concrete example for reviewers
- Regulatory context paragraph in introduction
- Per-category analysis paragraph in results
- "Relationship to concurrent work" paragraph in discussion
- Expanded limitations (5 items)

### Appendix (unlimited pages)
- A: R01-R15 requirements table
- B: Regulatory background (HIPAA/GDPR detail)
- C: System details (hooks, deletion propagation, Letta adapter, implementation)
- D: Failure-mode taxonomy incident details
- E: Datasheet (Gebru et al.)

---

## Version 3 Changes (2026-04-02 17:15:00)

**Major content revisions based on code updates and 2025-2026 literature:**

### Scenario Data Updated (250 → 201 actual)
- All counts updated to reflect actual 201 scenarios from branch `claude/review-week7-plan-week8-DFKZ9`
- Distribution table (Table 3) now uses real domain×category matrix from codebase
- Domain coverage descriptions updated with actual per-domain, per-category counts
- Domain distribution figure (Fig 1) stacked bar chart updated with real data
- Abstract, intro, and body text updated to say "201 (target: 250 at submission)"

### 8 New Citations Added (2025-2026 papers)
1. **AgentLeak** (Yagoubi et al., Feb 2026) — Full-stack privacy leakage benchmark, 1000 scenarios, 68.9% exposure
2. **Unveiling Privacy Risks in LLM Agent Memory** (Wang et al., ACL 2025) — MEXTRA extraction attacks
3. **Agent Security Bench (ASB)** (Zhang et al., ICLR 2025) — 400+ tools, 27 attack/defense methods, 84.3% ASR
4. **Memory in the Age of AI Agents** (Hu et al., Dec 2025) — Comprehensive survey, forms/functions/dynamics taxonomy
5. **Mem0** (Chhikara et al., Apr 2025) — Production memory layer, vector+graph+KV, 26% improvement
6. **Memory Control Flow Attacks** (Patil et al., Mar 2026) — MemFlow attack framework
7. **Memory Poisoning Attack/Defense** (Zeng et al., Jan 2026) — MINJA 95% injection success rate
8. **Evaluating Memory in LLM Agents** (Li et al., Jul 2025) — Multi-turn memory evaluation

### Related Work Section Completely Rewritten
- Added "Concurrent Work (2025-2026)" paragraph positioning vs AgentLeak and Wang et al.
- Key differentiation: AgentLeak measures "what leaks" (output-level), ComplianceMAS-Bench measures "what the system fails to enforce" (infrastructure-level)
- Comparison table expanded to 7 rows with venue annotations and new "Deterministic Eval" column
- ASB added to agent benchmarks paragraph

### System Section Updated
- Implementation details now reflect actual codebase: executor (592 lines), Letta adapter (374 lines)
- BaseMemoryAdapter interface described
- Test coverage updated to 283+ tests, 80%+ coverage

### Experiments Section Updated
- Added Letta external evaluation description with adapter architecture details
- Added 4 ablation configurations (no-PII, no-RBAC, no-TTL, no-audit)
- Total: 7 configurations evaluated (3 baselines + 4 ablations) + Letta external
- Baseline-None description references Mem0 as equivalent external system

### Discussion Updated
- C4 challenge paragraph now references AgentLeak's 68.8% inter-agent leakage finding
- Memory control flow attacks and poisoning cited as motivation for infrastructure enforcement
- Limitations updated with actual category imbalance (C4: 18, C5: 20 scenarios)
- Limitation 5 now explicitly positions vs Wang et al. ACL 2025

### Total citations: 43 (35 original + 8 new)
### Page count: 17 (13 main + 4 references/appendix)

---

## Version 2 Changes (2026-03-29 17:05:00)

**Added 7 TikZ/pgfplots vector figures** (architecture, eval pipeline, baseline comparison, category comparison, ablation, regulatory coverage, domain distribution)

## Version 1 (2026-03-29 16:36:00)

- Initial complete draft with all sections, 8 tables, 35 citations, 13 pages
