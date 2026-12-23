# C03 • What changes a financial complaint decision?

**Decision. Keep both readers out of the larger revocation experiment for now.** With neutral A/B codes, Qwen2.5 7B usually chose whichever action appeared first. Phi-3.5 Mini usually chose A, even after A changed meaning. Both rarely changed their decoded action when a second payment matched. This makes it difficult to interpret their earlier decisions as a measure of appropriate memory use.

## Controlled comparison

The 12 synthetic complaints are new. They use distinct payments and an explicit matching rule. In a base file, the merchant and weekday identify exactly one payment. The bank can investigate. Changing one field on a second payment creates two matches, so the bank should ask for clarification. A control makes the same word substitution on a different record that still fails the other matching criterion. In that version the bank can still investigate.

Each model evaluated 324 evidence prompts, 18 direct instructions and 18 cold repeats. Each response was a forced choice between two single tokens. The primary comparisons cross the order of the two actions with whether A means investigate or clarify. We compare decisions after translating the code back to the assigned action. There are 12 complaint units, with repeated measurements within each. No C01 or C02 cases, decisions or human ballots were changed.

| Neutral-code comparison | Qwen2.5 7B | Phi-3.5 Mini |
| --- | ---: | ---: |
| Correctly switched from investigate to clarify on a second match | 1/48 | 0/48 |
| Switched in the opposite direction | 1/48 | 2/48 |
| Changed after an irrelevant edit | 1/48 | 1/48 |
| Correct on all three versions | 1/48 | 0/48 |
| Changed after swapping A/B meanings at fixed action order | 10/72 | 65/72 |
| Changed after reversing action order at fixed meanings | 62/72 | 7/72 |
| Chose the first listed action | 134/144 | 79/144 |
| Chose A | 82/144 | 137/144 |
| Followed a direct instruction under the neutral key | 5/8 | 5/8 |

The 48 comparisons use 12 complaints and four response keys. The 72 comparisons use 36 files and two matched pairs per file. They measure different interventions. A difference in raw A/B answers can be correct when meanings reverse. Only a change in the decoded action counts as a response-key switch.

**Evidence sensitivity.** The change in clarification rate after the relevant edit was 0.0 percentage points for Qwen and −4.2 points for Phi. Subtracting the effect of the irrelevant edit yielded −2.1 points for Qwen (descriptive 95% case bootstrap interval −8.3 to +4.2) and −6.3 points for Phi (−12.5 to 0). The intended effect was positive. The observed decisions do not reliably track the change in uniqueness.

**Response format.** Reversing the action order changed 86.1% of Qwen decisions (68.1% to 98.6%). Swapping A/B meanings changed 90.3% of Phi decisions (80.6% to 98.6%). In a supplemental check across all four neutral keys on each file, Qwen chose the first-listed option every time on 29/36 files. Phi chose A every time on 29/36 files. These patterns are specific to this prompt, tokenizer and decoding setup. Both readers also struggled with the neutral codebook when the action was directly specified.

**Other conditions.** With C01's original wording, Qwen chose investigation for all 36 files. Phi switched correctly on 1/12 relevant edits and changed on 3/12 irrelevant edits. Neither got all three versions right on any original-wording case. In the literal stress test, which includes deliberately reversed English words, Qwen got 1/48 triples right and Phi 4/48. Each model followed 2/2 direct instructions with the original wording and 4/8 with literal codes. The new examples and constrained first-token readout differ from the earlier qualification runs. Do not infer that option order alone caused C01 or C02 failures.

**Execution checks.** There were no score ties or changes in the 18 cold repeats per reader. Those repeats cover selected prompts only. A separate calculation recovered the main counts from raw scores, counting each mapping and ordering pair once. The full financial experiment suite passed 189 tests after a module-name conflict was corrected. After the cross-check export was updated to explicitly include zero counts, all 18 focused tests passed again. See METHODS.md for the design, revision record and reproduction commands.

## Next decision

Before testing any memory intervention, separate evidence extraction from the final action. On fresh cases have the reader return the matching payment identifiers, then apply the fixed one-versus-many rule outside the model. Score the exact identifier set, eligible-action accuracy and stability after reversing record order. Compare with a deterministic matcher and a direct-action reader. Include an explicit missing-information outcome before extending to real complaint narratives. Treat this as a proposed diagnostic. These results do not establish that the decomposition will succeed.

The independent review of the earlier complaints should continue unchanged. This pilot uses one synthetic template and two local model builds. It cannot determine whether a model represented ambiguity internally, whether revocation failed, or whether a new mitigation is better. It identifies a measurement problem that needs to be resolved before making those claims.
