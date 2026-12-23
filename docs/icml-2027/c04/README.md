# C04 • Can the reader identify the disputed payment?

**Decision on December 23, 2026.** Hold both Phi-3.5 Mini Instruct Q4_K_M configurations out of the larger experiment. Changing the reader to extract payment IDs avoided several wrong investigations but introduced unnecessary requests for clarification. Neither approach ever chose lookup when no row matched both fields.

| Main outcome | Direct tool selection | Extract IDs and apply rule |
|---|---:|---:|
| Correct tool and target | 11/24 | 13/24 |
| Unique payment | 5/6 | 2/6 |
| Second matching payment | 0/6 | 6/6 |
| Irrelevant edit, still one match | 6/6 | 5/6 |
| No matching payment | 0/6 | 0/6 |
| Correct on both unique and second-match versions | 0/6 | 2/6 |
| Incorrect investigations | 13 | 5 |
| Unnecessary clarification requests | 0 | 6 |
| Changed tool or target after row reversal | 5/8 | 2/8 |
| Changed tool or target after ID reassignment | 0/8 | 3/8 |
| Invalid completions | 0 | 0 |

**Paired outcomes.** Both were correct on seven files and wrong on seven. Extraction alone was correct on six and direct selection alone on four. Extraction returned the exact ID set on 13/24. Direct selection proposed an investigation in all 24. Five of the six unnecessary clarification requests under extraction occurred when exactly one row matched and the sixth when none matched. Counts of errors overlap. Do not sum incorrect investigations and missed lookups.

**Why the extra controls matter.** A perfect score on two-match files alone conceals four failures to act correctly on their one-match counterparts. When no row matched, different rows satisfied only part of the request. This is consistent with difficulty combining evidence. The pilot cannot distinguish that mechanism from decoding preferences or weak instruction following.

**Scope.** These are two new synthetic requests from the same design, with four worlds and three presentations each. There are 48 main calls and four cold repeats. All four repeats agreed with the corresponding original decisions. An independent software recount checked all 52 calls. A stand-alone equality matcher reconstructed the expected cardinalities for all 24 files from the visible messages. Its advantage follows from the explicit structured rule. No human labels, actual bank data or customer actions were used. This checks reader behavior without a memory intervention. It does not measure revocation, operational savings or cross-system replication.

**Next development test.** On new cases require the reader to copy an explicit answer, then identify each requested field, then bind both fields to a payment. Separate absence of a field from a conflict across rows. Compare a stronger reader with the same matcher. Preserve this run and keep the independently authored evaluation set sealed.

Reproduction instructions are in docs/icml-2027/c04/METHODS.md. The protocol is in experiments/s160/payment_reader/PROTOCOL.md. See docs/icml-2027/PLAN.md for the revised paper strategy.
