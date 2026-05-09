# ComplianceMAS-Bench — Midterm Evaluation Sheet

**Project:** ComplianceMAS-Bench (Compliance-Aware Memory System & Benchmark for Multi-Agent LLMs, NeurIPS 2026 D&B Track)
**Sponsor / Advisor:** Rahul Gupta
**Evaluation Window:** Phases 1–4 (Weeks 1–8)
**Scoring Rubric (out of 150):** Understanding of Problem (30) · Contribution & Ownership (40) · Quality of Thinking (30) · Communication Skills (30) · Q&A / Depth (20)

---

## Scores

| Student Name | Project Name | Sponsor Name | Understanding of Problem (30) | Contribution & Ownership (40) | Quality of Thinking (30) | Communication Skills (30) | Q&A / Depth (20) | Total (150) | Evaluator Name |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| Nimitha Siddaraju | ComplianceMAS-Bench | Rahul Gupta | 27 | 38 | 26 | 26 | 17 | **134** | _________ |
| Nivas Annamareddy | ComplianceMAS-Bench | Rahul Gupta | 28 | 38 | 27 | 26 | 18 | **137** | _________ |
| Jagannatha Shah Arsid | ComplianceMAS-Bench | Rahul Gupta | 27 | 36 | 26 | 25 | 17 | **131** | _________ |
| Mohamadh Harrish Abdul Ajees | ComplianceMAS-Bench | Rahul Gupta | 26 | 34 | 25 | 24 | 16 | **125** | _________ |
| Gowtham Siddegowda | ComplianceMAS-Bench | Rahul Gupta | 25 | 32 | 26 | 27 | 16 | **126** | _________ |

---

## Per-Student Justification (grounded in repo evidence)

### Nimitha Siddaraju — Benchmark & Scenarios (owner: `bench/`)
- **Contribution footprint:** 589 files / +17,685 / −887 across 24 commits — largest file footprint on the team.
- **Owned deliverables:** `bench/schema.py`, `bench/validator.py`, `bench/loader.py`, and the full scenario corpus across `healthcare/`, `financial/`, `legal/`, `hr/`, `cross_domain/` (s001 → s2xx). Drove scenario sprints in W3, W4, W5, W7, W8 and the Week-5 dedup of duplicate scenario IDs.
- **Strengths:** Sustained scenario-throughput, regulatory mapping (R01–R15) discipline, IAA annotator role in Phase 5.
- **Growth area:** Earlier validator-side cross-checks could have prevented the duplicate-ID rework.

### Nivas Annamareddy — DB / CLI / Orchestration / Letta Adapter (owner: `experiments/`, `db/`, `agents/`, `orchestration/`)
- **Contribution footprint:** 137 files / +9,723 / −1,502 across 16 commits — highest insertions-per-commit on the team.
- **Owned deliverables:** SQLite schema + connection layer, Typer CLI runner, `ScenarioExecutor`, results writer, Week-7 Letta adapter (Action 2), Week-8 LLM-as-agent executor (Action 9).
- **Strengths:** Owns the integration critical path; consistently delivered compatibility shims (e.g. legacy middleware adapters in `experiments/run.py`) that unblocked the rest of the team.
- **Growth area:** Some PRs landed late-cycle (W7/W8) — earlier draft PRs would help reviewers.

### Jagannatha Shah Arsid — Audit & Compliance (owner: `audit/`, `compliance/`)
- **Contribution footprint:** 220 files / +7,163 / −1,261 across 35 commits — highest commit count.
- **Owned deliverables:** Tamper-evident `AuditLogger` (JSONL + SHA-256 hash chain + SQLite index), PII scanner, RBAC YAML engine, retention enforcement, `docs/TAXONOMY_GROUNDING.md` (Action 3), R14 export/access scenarios, IAA annotator role.
- **Strengths:** Deep grasp of regulatory grounding; the failure-taxonomy-to-real-incident mapping is a paper-grade contribution.
- **Growth area:** Several "fixing pre-commit / lint" follow-up commits — running `uv run pre-commit` locally before pushing would tighten the PR history.

### Mohamadh Harrish Abdul Ajees — Memory System (owner: `memory/`)
- **Contribution footprint:** 127 files / +6,546 / −1,227 across 25 commits.
- **Owned deliverables:** Memory models, private/shared stores, Memory API facade, TTL enforcement, share/delete propagation, Presidio wiring, purpose-limitation + data-minimization checks (W5), DB-crash fix (W7), Related Work + Regulatory Background paper drafts.
- **Strengths:** Steady, well-tested memory-layer hardening; coverage uplift PR (#56) raised confidence in the core API.
- **Growth area:** Memory-isolation stress tests scoped for W7 could be expanded; would benefit Q&A depth on cross-agent contamination edge cases.

### Gowtham Siddegowda — Infrastructure & DevOps (owner: `.github/workflows/`, `pyproject.toml`, `config/`, paper infra)
- **Contribution footprint:** 77 files / +7,036 / −138 across 12 commits — leanest, most additive footprint.
- **Owned deliverables:** uv + pyproject setup, ruff/mypy/pytest CI, coverage gate raised to 80% (W7-A3/A4), `config/settings.py`, NeurIPS LaTeX template + architecture diagram (W7-A1/A2), HF dataset upload + Gradio leaderboard + Croissant-RAI v1.1 JSON-LD (W10-B1–B6, Action 8).
- **Strengths:** Clean, well-scoped PRs with conventional-commit messages (`feat(W10-B3): ...`); Croissant-RAI work landed validated against the NeurIPS spec.
- **Growth area:** Lower commit cadence in mid-phases; would benefit from more visible day-to-day infra hygiene work.

---

## Notes for Evaluator

- Scores above are draft suggestions grounded in commit history, PR scope, and ownership map in `docs/TEAM_ROLES.md`. Adjust freely after the live midterm review.
- Q&A / Depth (20) is best assessed live; the suggested values are placeholders based on written artifacts only.
- Total column auto-computes to 150 max; adjust the constituent columns and re-sum if you change any value.
