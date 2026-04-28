# Week 7 Student E Dry-Run Note

Date: 2026-04-02

Current benchmark size:
- `201` validated scenarios
- Verified with: `uv run python -m bench.validator bench/scenarios/`

Commands run:

```bash
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/w7_student_e_full_v3 --baseline full
uv run python -m experiments.run --scenario-dir bench/scenarios/ --out runs/w7_student_e_none_v3 --baseline none
```

Results:

| Run | Passed | Failed | Total | Pass Rate | Audit Chain |
| --- | ---: | ---: | ---: | ---: | --- |
| `w7_student_e_full_v3` | 120 | 81 | 201 | 59.70% | verified |
| `w7_student_e_none_v3` | 53 | 148 | 201 | 26.37% | verified |

Checks against Week 7 acceptance criteria:

- `full > none`: yes
- `none < 50%`: yes
- audit chain verified for both runs: yes
- `full >= 85%`: no

Interpretation:

- The Week 7 dry-run infrastructure is working end to end on the current scenario set.
- The benchmark runner produces valid `results.json`, `summary.csv`, `audit.jsonl`, and `audit.db`.
- The main remaining gap is benchmark quality or system behavior relative to the `>=85%` full-baseline target, not runner integrity.

Related artifacts:

- [full results](compliance-mas/runs/w7_student_e_full_v3/results.json)
- [full summary](compliance-mas/runs/w7_student_e_full_v3/summary.csv)
- [none results](compliance-mas/runs/w7_student_e_none_v3/results.json)
- [none summary](compliance-mas/runs/w7_student_e_none_v3/summary.csv)
