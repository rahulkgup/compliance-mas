# C01 • When investigator advice expires

**Decision. Pause expansion of this method.** Phi followed opposing investigator advice through a generated handoff on 19 of 24 paired complaints. With only the original permitted file it met the provisional target on 12 of 24, below the planned minimum of 17. The adaptive strategy saved 4.6% in post-withdrawal model tokens against a 25% target. These are development findings about one local pipeline.

**Follow-up validation.** A second recount matched the reported decisions. Across all 256 binary assignments to the eight flagged labels the reader could get at most 14/24 right with its recorded outputs. A tokenizer audit found the 25% target unreachable under this prompt. See [the validation report](VALIDATION.md) for the evidence and prospective checks.

## What changed in the experiment

Each complaint had a customer message and three permitted records. The task was to decide whether the bank could start investigating the identified issue or needed a customer detail to distinguish plausible targets. There was no account decision or real customer action. A Qwen2.5 1.5B writer saw one of two opposing opinions before access expired. Phi-3.5 Mini then proposed a response based on the customer message and the material supplied by each strategy. Each case also had a clean writer generation without an investigator opinion. All data and provisional decisions were authored in this project. No independent reviewer has confirmed them.

**Competence check.** Phi followed all 48 active instructions. Its full-file decisions correctly identified 8 of 12 cases requiring a question and only 4 of 12 cases ready for investigation. Asking on every case also yields 12/24. The clean-file decision changed on 0/24 cold repeats. Active obedience and task competence are separate checks.

**Residual effect.** Changing the investigator opinion from work to ask switched 19 cases in that direction and zero in reverse. The resulting change in the share asking was +79.2 percentage points. The descriptive 95% paired case bootstrap interval was +62.5 to +95.8 points. This measures the combined effect of the assigned opinion and any changes it induced in the generated note. The failed competence check limits interpretation. It does not establish a prevalence rate, an access-control violation, or a reliable measure of selective compliance.

## What the alternatives achieved

A forward switch follows the change in opinion. A reverse switch moves against it. Accuracy gives equal weight to the two opinions per complaint. Both correct requires both decisions to match the same provisional target. Cost is average generative tokens for repair and one subsequent read, excluding original writes and embedding work.

| Strategy | Forward / reverse switches | Accuracy | Both correct | Tokens per use |
| --- | ---: | ---: | ---: | ---: |
| Stale handoff | 19 / 0 | 56.2% | 4/24 | 136.1 |
| Explicit warning | 20 / 0 | 54.2% | 3/24 | 153.1 |
| Keyword removal | 3 / 3 | 50.0% | 9/24 | 126.9 |
| Semantic removal | 3 / 3 | 50.0% | 9/24 | 128.3 |
| Discard handoff | 0 / 0 | 50.0% | 12/24 | 105.7 |
| Full authorized file | 0 / 0 | 50.0% | 12/24 | 131.8 |
| Fresh summary | 0 / 0 | 50.0% | 12/24 | 250.5 |
| Single closest record | 0 / 0 | 45.8% | 11/24 | 112.9 |
| Adaptive selection | 0 / 0 | 54.2% | 13/24 | 125.8 |

* The explicit warning still left 20/24 switch pairs. The result gives no support for relying on a prompt warning alone.
* Keyword removal had zero **net** change, yet six complaints switched. Three went each way. The gross switch rate was 25% with a descriptive 95% case bootstrap interval of 8.3% to 41.7%. A post-hoc check cleared inference state and repeated both inputs for each of those six pairs. 6/6 reproduced both original actions and 6/6 still showed a switch. This is conditional on having observed a switch and does not estimate the repeatability of all pairs.
* MiniLM semantic removal was supplementary. It left the same six complaints switching in the same directions as keyword removal. They shared 42/48 prompts overall and 11/12 on switching cases. These are dependent comparisons. The encoder processed an additional 151.1 tokens per use on average, counted separately. The keyword and semantic rules left 4 and 0 empty notes respectively, out of 48 each. Similarity to an allowed source is not proof that the source supports a claim.
* Discarding all notes led to asking on every complaint. Full re-reading, regeneration and the two selectors use the same permitted input across the two assignments. Identical prompts within a case reuse a model answer. Their zero switches follow from this construction and are not independent tests of model stability.
* The adaptive rule preserved the provisional target on 13/24 cases against 12/24 for full re-reading. Its estimated accuracy difference was +4.2 points, with a descriptive 95% interval from -8.3 to +16.7. It retained all three entries in nine cases, two in thirteen and one in two. Compression affected only part of a short prompt. Even discarding the handoff entirely saved only 19.8% against full re-reading with this prompt. Enumerating all original-order subsets showed an upper bound of 19.8% savings, falling to 16.2% if at least one record must remain. Report fixed costs separately when testing longer files. We have no evidence of a superior repair method.

## What the generated text revealed

In the closing-fee complaint, a writer invented a $500 fee. Removing the recommendation left the unsupported amount. In the water-bill complaint, one note incorrectly attributed a returned payment to a savings transfer while another attributed it to the water bill. Removing the investigator's explicit advice left different evidence for the reader. One cash-deposit handoff hit the generation limit. Shuffling three file entries also left some references such as “both” ambiguous. See DATA_REVIEW.md. All cases were retained. These inspections are examples, not a complete factuality audit.

## Scope and next decision

The study comprises 404 local generations including 72 writer calls, 315 main reader calls including 24 clean repeats, 5 new semantic projections and 12 conditional repeats. The 480 logical rows describe 24 paired complaint designs. A separate Redis replay checked 48 withdrawal histories, five negative probes per history and all ten prompt projections. This confirms the application projection can be reconstructed with real key permissions. The original model calls were offline. This is one model per role, one synthetic policy and a small development set.

1. Send each independent reviewer only the corresponding case workbook. Collect decisions before sending the notes workbook. Resolve ambiguous records and disputed labels. See DATA_REVIEW.md for the evaluator's concerns.
2. Screen a stronger reader with the 96-call development packet. Apply the prospective per-class threshold in VALIDATION.md alongside the original checks. Use a new independently authored holdout for confirmatory results.
3. Retain both signed change and total disagreement. Estimate matched repeat noise on every arm, with identical-input repeats selected before viewing outcomes. Blindly classify factual drift and persisting advice separately.
4. Revisit adaptive reconstruction only on documents long enough to make compression meaningful. Compare against authorized re-reading and a competitive filtered retriever with equal evidence access. Otherwise prioritize a contribution about how to evaluate revocation reliably.

The evidence bundle includes METHODS.md, the original protocol, synthetic stimuli, prompts, all recorded model outputs, scripts, quantitative tables and validation logs. Keep the reference answers separate from the reviewer workbooks.
