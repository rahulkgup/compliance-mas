# Financial agent memory studies

Start with the [revision 6 study plan](PLAN.md) and [pre-C05 novelty review](novelty/README.md). The records below are synthetic development evidence. None is an independently labeled holdout, a production audit, or a certification of legal compliance.

| Study | Evidence | Scope |
| --- | --- | --- |
| [D05 field handling](d05/D05-reader-diagnostic.md) | [16 decisions](d05/D05-authorized-fields.csv) | A label-only control and deterministic service fields. Raw databases remain outside Git. |
| [D05 Redis](d05/redis-pilot/README.md) | [Outputs](d05/redis-pilot/tables/) | Source denial and a readable handoff on a disposable Redis instance. |
| [D05 balanced](d05/balanced/README.md) | [Replay](d05/balanced/METHODS.md) | Two model families, two adapters, one task. The matched integrations do not establish independent replication. |
| [C01 complaint handoffs](c01/README.md) | [Checks](c01/VALIDATION.md) | The assigned opinion could change the writer's facts. Labels are provisional. |
| [C02 reader screen](c02/README.md) | [Replay](c02/METHODS.md) | A 7B reader on the same 24 complaints. |
| [C03 response coding](c03/README.md) | [Replay](c03/METHODS.md) | Evidence sensitivity versus option order and label preference. |
| [C04 payment reader](c04/README.md) | [Replay](c04/METHODS.md) | Direct tool choice versus ID extraction on two new requests. Neither met the expansion criteria. |
| [C05 evidence reasoning](c05/README.md) | [Replay](c05/METHODS.md) | 224 calls across Phi and Qwen 7B. Neither passed. |

## Reproduce the archived comparisons

From the repository root use Python 3.12 and pytest. The following check uses saved decisions only. It needs no model download, network service or third-party store.

```sh
python -m pytest -o addopts='' -q tests/test_experiments/test_s160_archives.py tests/test_experiments/test_s160_evidence_reader.py
```

The tests verify the frozen input digests for C01, C03 and C04, then rebuild all files in six earlier tables directories. The C05 tests verify both model archives and replay both sets of tables and compare their bytes. The C01 digest refers to the preserved [original design](../../experiments/s160/complaints/design.as-run.txt) as explained in the [source record](c01/METHODS.md#source-record). C02 verifies the source hashes inside its run manifest. Native store replay and new inference are separate checks. See each study's instructions for pinned versions and setup.

## Independent review

Use the [banking workflow procedure](practitioners/README.md) to check whether real constraints change the decision. Only the blank worksheet goes to practitioners.

Keep this directory, the source code and model results away from blinded reviewers. The [coordinator procedure](c02/REVIEW.md) releases C01 cases before note review. Install the dev extra for spreadsheet tests. Keep completed ballots, reviewer identities and eligibility checks in a private folder outside the checkout. The default private-review directory is ignored as an additional precaution. Verification of workbook structure is separate from human assessment of the underlying policy and labels.
