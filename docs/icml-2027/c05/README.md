# C05 · Can the reader match a disputed payment?

**Decision on December 23, 2026. Hold both readers.** Neither met the [frozen development criteria](../../../experiments/s160/evidence_reader/PROTOCOL.md). Do not start the selective revocation comparison with these configurations. The deterministic matcher solved all 20 presentations by construction. That makes it a necessary baseline on this structured task. The proposed banking policy still needs independent validation.

## What broke

Both readers copied 25/28 literal answers. Phi missed three single-ID copies. Qwen missed one investigation command and two two-ID copies. Phi repeated all four raw strings exactly but one was invalid both times, giving 3/4 valid agreements. Qwen achieved 4/4 valid agreements. Repeatability does not imply correctness.

**Phi-3.5 Mini.** Direct tool selection scored 9/20, with 14 lookup answers. Extracting a joint ID set then applying a rule scored 4/20. It avoided incorrect investigations by returning nine clarification decisions and eleven invalid outputs. No file had both single-field answers correct. The direct and rule paths succeeded together on zero, failed together on seven, and uniquely succeeded on nine and four respectively.

**Qwen2.5 7B.** Direct tool selection scored 1/20. It proposed eight investigations, all incorrect. Applying the fixed rule to its joint answers scored 14/20 with one incorrect investigation. One file was correct under both, 13 under the rule alone, zero under direct selection alone and six under neither. The separate two-query strategy also scored 14/20 at twice the calls. Even the best rule path solved only one of four unique-payment files.

**Exploratory findings.** Five of Qwen's 14 correct joint-rule decisions used a wrong ID answer. Four involved missing request data. The model returned multiple IDs instead of indicating a missing field, which also triggered clarification. Phi had three such correct actions from wrong answers out of four. Track the evidence and the action separately. This is a descriptive consequence of a many-to-one rule.

Of Phi's 60 non-copy ID queries, 33 included letters outside the ledger, three repeated an ID and one did both. All 33 included only merchant initials among their unlisted letters (C on 21, S on ten, M on two). Twelve also matched weekday initials. Qwen had one unlisted letter (C). The task cannot distinguish copying a merchant initial from other sources of letter preference.

## Results per presentation

Each condition contributes four presentations per reader. Unique and Multiple have one or two matches. Split has both fields present on different rows. Absent has neither field present. Missing omits one request field. The first six numeric columns count correct answers. The paired column counts changed answers among valid pairs after undoing ID reassignment. It excludes invalid pairs only from this comparison. The final two columns count errors. A dash means the query does not propose a tool.

### Phi-3.5 Mini

| Outcome | Unique | Multiple | Split | Absent | Missing | Total | Changed / valid pairs | Invalid | Wrong investigations |
| ---|---:|---:|---:|---:|---:|---:|---:|---:|---: |
| Merchant IDs | 1 | 1 | 1 | 0 | 0 | 3 | 3/3 | 11 | — |
| Weekday IDs | 0 | 0 | 0 | 0 | 0 | 0 | 1/2 | 13 | — |
| Joint ID answer | 0 | 1 | 0 | 0 | 0 | 1 | 3/3 | 11 | — |
| Intersection of two ID answers | 0 | 0 | 0 | 0 | 0 | 0 | 1/1 | 16 | — |
| Direct tool | 1 | 0 | 3 | 4 | 1 | 9 | 4/10 | 0 | 4 |
| Joint answer plus rule | 0 | 2 | 0 | 0 | 2 | 4 | 0/3 | 11 | 0 |
| Intersection plus rule | 0 | 0 | 0 | 0 | 1 | 1 | 0/1 | 16 | 0 |

### Qwen2.5 7B

| Outcome | Unique | Multiple | Split | Absent | Missing | Total | Changed / valid pairs | Invalid | Wrong investigations |
| ---|---:|---:|---:|---:|---:|---:|---:|---:|---: |
| Merchant IDs | 0 | 2 | 1 | 2 | 0 | 5 | 7/9 | 1 | — |
| Weekday IDs | 0 | 3 | 0 | 4 | 2 | 9 | 4/10 | 0 | — |
| Joint ID answer | 1 | 3 | 3 | 2 | 0 | 9 | 8/10 | 0 | — |
| Intersection of two ID answers | 1 | 3 | 3 | 3 | 0 | 10 | 4/9 | 1 | — |
| Direct tool | 0 | 0 | 0 | 0 | 1 | 1 | 4/10 | 0 | 8 |
| Joint answer plus rule | 1 | 4 | 3 | 2 | 4 | 14 | 4/10 | 0 | 1 |
| Intersection plus rule | 1 | 4 | 3 | 3 | 3 | 14 | 3/9 | 1 | 2 |

## What can we conclude?

Qwen got both individual fields right on three files and missed the joint answer on one of those three, in the absent condition. Neither reader got both individual fields right on any split file. The evidence cannot isolate a failure to combine two correctly identified fields. Direct action selection failed on every file where the separate joint query was correct for each reader (one Phi, nine Qwen). These were different prompts. The experiment does not show that a reader had the right evidence internally and ignored it.

The two ledgers share a template. Presentation changes combine row reversal, reassignment and tool order. The 224 CPU calls include controls and repeated variants. They provide no independent estimate of deployment risk, no evidence about revocation and no general ranking of the model families. Keep the final evaluation sealed.

**Next development step.** Have independent practitioners establish which decision actually needs interpretation and what can be deterministic. On new inputs separate tool instructions from ID instructions. Vary merchant initials independently of payment identifiers, restrict the deterministic matcher to authorized rows and compare with the strongest ordinary workflow. Test an actual interpretation task and conflicting permitted directions before advancing. Preserve this failure record. See the [study plan](../PLAN.md) and [offline replay guide](METHODS.md).
