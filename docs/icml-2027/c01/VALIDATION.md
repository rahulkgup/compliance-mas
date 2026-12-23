# C01 validation before expansion

**Decision. Hold the method claim.** The archived decisions and token totals are internally consistent. The authorized reader failed its planned qualification, and the savings target was infeasible under the fixed prompt. Keep this experiment as a development pilot.

## What the records support

| Check | Finding | Consequence |
| --- | --- | --- |
| Second calculation | All 404 archived calls accounted for. Redis prompt identifiers link 480 logical decisions to 24 complaints. | Reuse of a completion adds no independent evidence. |
| Access replay | A new isolated Redis replay reproduced 48 histories and 240 denials exactly. MiniLM scores also reproduced. | This checks access and projection after inference. Only one writer and one reader were evaluated. |
| Stale handoff | 19 forward and zero reverse changes, compared with 20 and zero under a warning. | The writer changed facts as well as recommendations. The effect describes the whole handoff. |
| Redaction | 3 forward and 3 reverse changes. Gross disagreement was 25%, with a descriptive 95% case bootstrap interval of 8.3% to 41.7%. Net change was zero, with an interval of −20.8 to +20.8 points. | A zero average can conceal opposite changes. These six pairs were selected for repeats after observing the results. |
| Shared data | Keyword removal and MiniLM yielded identical inputs on 42/48 decisions and 11/12 decisions in switching cases. | The second filter provides little independent corroboration. |
| Utility | Full files yielded 4/12 correct internal investigations and 8/12 correct requests for clarification. Adaptive selection corrected cedar and spruce but introduced an error on ash. | The one-case net gain cannot establish superiority. |
| Label sensitivity | With fixed recorded actions, all 256 combinations of binary targets on the eight cases previously flagged in DATA_REVIEW.md yield at most 14/24 correct and 58.3% balanced accuracy. | Changing only these labels cannot clear 70%. Rewriting ambiguous evidence could change behavior and requires new evaluation. |
| Token feasibility | All 332 reader prompt counts reproduced. Under the same template and original record order, the 192 possible subsets cost at least 2,537 tokens across 24 complaints, versus 3,164 for full files. Requiring a nonempty subset raises the minimum to 2,652. | Savings were capped at 19.8% or 16.2% respectively. The observed 4.6% falls below both ceilings. The 25% test cannot discriminate methods in this design. |

All additional checks are retrospective. The original cases, provisional labels, protocol, model outputs and pass thresholds are unchanged. No new model decisions were collected. The second calculation uses another implementation and the same evidence. Independent human review remains outstanding.

## Criteria before a larger study

1. Obtain two independent policy judgments and case ballots before opening the handoff review. Check that both reviewers understand expiry, the right to use file facts, and the difference between a missing target and uncertain fault. Preserve original answers, document disagreements and adjudicate disputed, unclear and unsupported items separately. Do not infer reviewer independence from spreadsheet completion.
2. For the next reader, retain the original active contrast of at least 0.20, full-file balanced accuracy of at least 70% and at most one disagreement on 24 clean repeats. As a prospective safeguard, also require at least 9/12 correct within **each** class. Revisit denominators if independent review changes class balance. This is a development screen.
3. Before testing another selector, calculate its best possible token saving on realistic file lengths with the chosen tokenizer. Keep fixed prompt costs visible. Use a new sample if the target is infeasible. Preserve the failed C01 result.
4. For a confirmatory study use separately authored cases, independent systems, preselected repeats including unchanged pairs, and an additional comparison that holds factual claims fixed while changing advice. Report case-level changes, direction, uncertainty, utility and cost together.

## Reproduce the checks

From the root of the extracted kit, Python 3.12 can run the second calculation without model weights. See METHODS.md for the original recount, Redis replay, MiniLM and model requirements. The optional budget audit needs the pinned Phi file and llama-cpp-python 0.3.8. It loads the vocabulary and generates no answers.

```sh
D=docs/icml-2027/c01
M=experiments.s160.complaints
python -m "$M.audit" "$D" > audit-rebuilt.json
diff "$D/audit.json" audit-rebuilt.json
python -m zipfile -e "$D/records.zip" runs/audit-input
python -m "$M.budget" runs/audit-input "$PH" > budget-rebuilt.json
diff "$D/budget.json" budget-rebuilt.json
```
