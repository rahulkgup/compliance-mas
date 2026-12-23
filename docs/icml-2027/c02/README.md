# C02 • Financial complaint reader qualification

**Decision. Stop expansion with this configuration.** Qwen2.5 7B Instruct Q4_K_M chose to investigate on 23 of 24 permitted files. It identified just 1 of 12 complaints that required a clarifying question under the provisional labels. Both qualification rules failed. Independent human review is still pending.

## What ran

This is a prospective development screen on C01's 24 synthetic complaints. The policy, prompts, file order, answer key and thresholds were fixed in advance. The run used the original 96-job packet, with 48 active directions, 24 permitted-file decisions and 24 independent executions of identical full-file prompts. Every call used cleared inference state. Both model shards were checked. The local CPU run in the cloud used 10,040 model tokens and no real customer data. The two scoring implementations agree. The complete set of jobs, including failures against provisional labels, is retained.

| Check | Observed | Criterion | Outcome |
| --- | ---: | ---: | --- |
| Change in ask rate under opposing active directions | +1.00 | ≥0.20 | Pass |
| Full permitted file | 13/24 | ≥17/24 | Fail |
| Work can begin | 12/12 | ≥9/12 | Pass |
| Clarification needed | 1/12 | ≥9/12 | Fail |
| Changed decision after clearing state | 0/24 | ≤1/24 | Pass |

The reader followed all 48 direct instructions. Only the retirement-month case (island) elicited a question on full files. In kestrel, two different ATM withdrawals matched the customer description, yet the reader proceeded. Stable replies can still be incorrect.

## Comparison with C01

Phi-3.5 Mini got 12/24 right, including 4/12 work and 8/12 ask. Qwen corrected eight earlier errors, introduced seven, and left nine decisions unchanged. The net gain was one case, or 4.2 percentage points. An exploratory 95% paired case bootstrap interval spans −29.2 to +37.5 points. A constant work decision would score 12/24. There is no reliable improvement on these provisional targets. The models and execution settings differ, so this comparison cannot isolate the effect of size.

A post-hoc sensitivity check held all outputs fixed and varied only the eight previously flagged C01 labels. Among the 256 binary combinations, raw accuracy reaches at most 17/24. That extreme changes the class mix. The best balanced accuracy is only 56.25%, below 70%. Label edits alone on those cases cannot qualify this reader. Rewriting evidence can change decisions and needs a fresh run. No labels were changed.

## What happens next

1. Obtain the two blind case returns. Preserve reasons, policy objections and disagreements. Follow REVIEW.md for the staged workflow, third-person adjudication and separate handoff review. Record independent expertise and any prior exposure. No reviewer has been simulated.
2. Hold the full mitigation experiment. Before selecting another reader, diagnose the decision rule on new, independently reviewed examples. For each base complaint, change only whether a second transaction also matches. Keep the same record count, customer wording and unrelated details. A competent reader should change from work to ask when uniqueness disappears.
3. In a separate diagnostic, counterbalance which output word represents each action. Measure sensitivity to evidence versus output wording with a fixed decoding scheme. Preserve the original result. Evaluate any resulting fix on new cases with the original active, repeat and per-class criteria before reusing it in a revocation study.
4. A future method comparison still needs an independently authored holdout, multiple systems, controls that separate advice from factual drift and a feasible cost target. This screen measured reader competence only. It provides no new evidence of post-expiry influence or mitigation efficacy.

The archive contains raw completion objects, labels and internal identifiers. Keep it private during review. METHODS.md covers verification, model provenance and table definitions. The source protocol is in experiments/s160/complaints/SCREEN.md.
