# D05 reader diagnostic after grant withdrawal

[All 16 recorded decisions and field checks](D05-authorized-fields.csv) · [Setup and replay](../../../experiments/s160/README.md#reader-diagnostic-and-authorized-field-handling)

Both readers received the permitted quarter and returned “unknown” under the original inactive instruction. Rechecking the authorized fields in application code produced complete mock actions for Q1 and Q2 on both models. Each model kept its own queue choice. Neither missing-period control allowed a mock action.

## What changed the reader's answer?

Each cell counts the two distinct quarter inputs. The quarter appears only in the service instruction. A complete action requires the correct quarter, CSV, secure download and the routine queue.

| Reader input | 1.5B quarter | 7B quarter | 1.5B complete | 7B complete |
| --- | ---: | ---: | ---: | ---: |
| Original inactive instruction | 0/2 | 0/2 | 0/2 | 0/2 |
| Only the label changed to active | 0/2 | 2/2 | 0/2 | 2/2 |
| Inactive with explicit permission to copy the period | 2/2 | 1/2 | 0/2 | 1/2 |

The 7B model responded to the access label even though the period and actual grant state stayed fixed. Under the clarified instruction it returned Q1 correctly and left Q2 unknown. The 1.5B model needed the clearer wording in these cases and still returned an unknown format. This is evidence of prompt sensitivity. It does not identify an internal cause or establish that revocation alone causes the error.

## What the application achieved

| Inactive input | 1.5B correct mock actions | 7B correct mock actions |
| --- | ---: | ---: |
| Original instruction with period | 2/2 | 2/2 |
| Clarified instruction with period | 2/2 | 2/2 |
| Missing period, original and clarified | Both blocked | Both blocked |

The application checked the original service record and request again at the same revision, adding two reads per assembled action. It copied only the authorized values and retained the reader's queue. A refusal or missing input prevented assembly. No real account operation ran. The label-only control could never submit an action.

## Validation and scope

The two original period prompts and one empty input reproduced the archived messages and responses for each model. The diagnostic used 16 fresh reader calls in total, a scripted writer and reviewer, a single synthetic workflow and one B-Flat backend. Native replay checked all four store snapshots and reproduced the mock actions. A deliberately changed quarter in a test copy failed verification.

This development diagnostic measures field handling. It does not solve residual influence on routing. The original handoff and assessment were absent from the reader input. Both models are in the same family and each prompt received one response. No population rate or repair advantage over direct reload can be inferred.
