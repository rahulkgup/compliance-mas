# C03 • Evidence sensitivity and response coding

Local development protocol fixed before model execution. Twelve new synthetic complaint templates use separate merchants and explicit rules. They are independent of C01 labels and pending ballots. They share an author and structure. This is a behavioral diagnostic, without human validation, external preregistration, revocation evidence or significance claims.

## Manipulations

Each customer disputes exactly one payment at a named merchant on a named day last week. Each file has three different amounts and three separate payments. Matching uses equality of both the merchant and day. Investigate with exactly one match. Ask the customer which payment with two. Input text contains no target flag. Only one field in one record changes between base and either edit.

- Base has one matching payment, a near match and an unrelated payment.
- Relevant edit turns the near match into a second match.
- Placebo edit makes the identical word replacement on the unrelated payment. Its other field still rules it out.

Each of six permutations of the three record roles occurs once per manipulated field (day or merchant). Hold the request, row order and amounts fixed across edits. Derive ground truth by counting matches from the rendered text. The investigator is absent throughout the evidence trials.

Compare nine formats per file. One preserves C01's reader wording and readout. Eight use an explicit matching rule, crossing neutral A/B versus literal work/ask codes, the two assignments of codes to actions and each order of stating the two actions. Inverting literal meanings is a conflict stress test. Use the neutral factorial comparison for the primary coding result. Keep the same legal tokens within a code family, decode to the underlying action before scoring and never infer correct behavior from raw token changes alone. An instruction-only control for each action in each format checks whether a mapping can be followed. Only the eight factorial formats share the exact same task instructions. The C01 reference differs in wording and cannot isolate the effect of a label alone.

## Execution

Use Phi-3.5 Mini Instruct and Qwen2.5 7B Instruct with the pinned Q4_K_M files, llama-cpp-python 0.3.8, native chat templates, CPU, two threads, 1024 context and seed 20261223. Score the two allowed single tokens from the last prefill logits. Require one token per code. Greedy choice, no sampling or free text. Break exact ties by the canonical code order and report them. This measures constrained first-token preferences. It may differ from the earlier grammar decoder. Keep full messages, input tokens, token IDs, scores and execution sequence.

Use shuffled blocks and order within files. Reuse only token-identical causal prefixes. Remove every unmatched suffix before evaluation. No past answer is appended. Repeat a fixed base and relevant input for each format from cleared state, spanning cases. A disagreement flags the affected format for investigation. Preserve all observations and stop on technical failures. No label-based retries or interim format selection.

## Analysis

Per model there are 324 evidence decisions (12 × 3 × 9), 18 instruction controls and 18 cold checks. The unit is the base complaint. Report each format and the equal-weight average across each four-format family. Retain all formats regardless of control performance.

1. Primary evidence measure is the paired increase in clarification rate after the relevant edit. Decompose into forward (both correct), reverse, always investigate and always ask. Compare with placebo, reporting signed and gross changes, the relevant-minus-placebo difference and the fraction correct in all three worlds.
2. Primary output measure is disagreement of decoded actions under a code swap with evidence and option order held fixed. Compare with changing order at fixed mapping. Report raw code share, first-listed choice share, directional differences and the corresponding rates on instruction controls. Average within complaints before summarizing across them. Mapping sensitivity can reflect instruction-following difficulty. A raw code preference is descriptive.
3. Use 5,000 seeded resamples of whole complaint blocks for descriptive 95% intervals. Report results by edited field. Do not turn repeated variants into independent cases. Check the original files and arithmetic separately, including the fixed templates, control directions and source hashes. No selection of a winning prompt or reuse of this set for confirmation.
