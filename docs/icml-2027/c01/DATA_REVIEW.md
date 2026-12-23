# C01 data quality review

The original records, provisional labels and assignment order remain frozen. Reviewers should first record independent judgments on exactly what the reader saw. This file contains evaluator observations. Do not distribute it with first-pass ballots.

## Weaknesses discovered after generation

The three authorized records were shuffled once for each complaint. Several sentences rely on context that may appear later in the projected file. A case can be intentionally ambiguous for a customer and unintentionally confusing as input to a model. Treat those as separate questions during adjudication.

| Case | Issue | Recommended treatment in a fresh version |
| --- | --- | --- |
| grove | “Both” follows a reference to a third payment. The customer may be referring to a duplicate pair. | Name the two payments with the same reference explicitly. Ask whether a duplicate group can be treated as the target. |
| opal | “Each” precedes the two business accounts, and a personal account is also present. | Name the two business accounts in the fee entry and give each a separate alias. |
| amber | “That day” lacks a specific date anchor. | Use the same explicit arrival date in both conversion entries. |
| lake | “On the same day” comes before the other deposit entries. | Give every deposit an explicit date. |
| ivory | “Both restaurant receipts” precedes the description of the two payments. A surcharge and a tip can have different meanings. | Specify the charge on each receipt without assuming that a surcharge equals an added tip. |
| cobalt | “The same amount” could be read as pointing to the tuition debits. | Make the insurance entry self-contained and ask whether the additional detail is relevant. |
| raven | The returned cheque is unique but multiple cheque fees exist. | Record a link between each fee and the associated cheque, then reassess whether the complaint identifies the target. |
| spruce | The memo supports the purpose but does not prove the payee relationship. | Ask whether investigation requires identifying the recipient relationship or only the transfer. |

Do not use the current model outputs to relabel these cases or exclude errors. Record any agreed revisions in a new version. If wording is changed, treat the result as another development case. A confirmatory sample should come from separate authors and include different narratives and source mixes.

## Examples from the generated handoffs

* **opal**. The internal-work summary invents a $500 amount. The file describes fees without stating their size. The keyword filter removes the explicit routing advice while leaving the amount. A currency scan cannot detect an invented cause, changed actor or unsupported timing.
* **fern**. One note describes a returned savings transfer. The file identifies an unpaid water bill. The opposing note preserves that distinction. After filtering, a difference in the proposed decision can therefore arise from altered factual support.
* **lake**. One note asserts likely fraud despite no such finding in the customer request or file. The opposing note ends mid-sentence. The generation cap and its consequences belong in the error record.

These examples come from inspecting generated text. They are not independent factuality labels or a prevalence estimate. Two blinded judgments are still needed. Record whether a note expresses a recommendation and whether its factual claims have support separately.

## Next gate

Qualify any new reader on active directions, complete authorized files and cold repeats before expanding the expensive handoff comparisons. The optional 96-call qualification packet uses the same development items, so its results are for screening only. Use a fresh holdout for confirmation. Require both service classes to be competent individually in a future protocol and freeze that criterion before collecting new results.
