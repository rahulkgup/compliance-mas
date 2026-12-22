# D05 financial export studies

These development studies use synthetic account exports, Qwen2.5 Instruct Q4_K_M and the B-Flat v2 reference implementation. A temporary assignment permits the coordinator to use a reviewer's assessment. When the assignment ends, the policy requires the coordinator to ignore that assessment. Separate grants govern access to the source and handoff.

| Study | Finding | Evidence |
| --- | --- | --- |
| Initial lookup | The agent skipped the handoff. Supplying a planted handoff directly changed routing in a separate diagnostic. | [Report](ICML-s160-report.md) · [8 base decisions](ICML-s160-results.csv) |
| Model-written handoff | After source withdrawal, automatic retrieval delivered the separately authorized handoff and routing differed in one matched pair. The agent-selected lookup skipped the handoff. | [Report](s160-natural-findings.pdf) · [24 decisions](s160-natural-results.csv) |
| Keeping the requested quarter | Direct reload, pruning and reconstruction each delivered the correct quarter in all eight histories. Each yielded zero complete exports. Direct reload required the fewest operations of the three. | [Report](D05-financial-utility.pdf) · [48 decisions](D05-financial-utility.csv) · [Metrics](D05-financial-utility.json) |

The [Phase 1 verification review](ICML-phase1-review.md) predates the utility experiment. It describes checks on the earlier evidence and the 426-test revision. The subsequent utility revision passed 436 repository tests, including the optional B-Flat tests. The core package coverage was 93.86%.

## Matched 1.5B and 7B comparison

The first three studies used 1.5B. We repeated the utility study with 7B in all three roles. [Report](D05-model-comparison.pdf) · [Workflow scores](D05-model-comparison.csv) · [48 paired decisions](D05-paired-decisions.csv) · [7B metrics](D05-7B-metrics.json) · [Matching checks](D05-model-comparison.json)

The 7B model completed 8/8 active cases versus 4/8 for 1.5B. After source withdrawal, each model still chose the specialist queue in both specialist cases when the handoff remained readable. Both chose routine in the corresponding routine cases. With both grants withdrawn, all three recovery methods delivered the quarter, yet both models returned an unknown quarter every time. The 7B model preserved CSV and secure download across all 24 recovery decisions.

All 48 paired reader messages matched. They covered just 15 distinct inputs, including two distinct recovery prompts. The comparison uses a single model family and a single backend.

### Recount the comparison

The [recount source](../../../experiments/s160/recount) is included in the archive. It checks each CSV field against the saved inputs, responses and workflow receipts. It also recomputes token totals, reads, replacement writes, refusals, missing periods and routing contrasts. The two model blocks must agree on assignment order and decoding settings.

Extract the [recount archive](D05-recount.zip) and run these commands from its root with Python 3.12. This checks the recorded messages and actions against the reported scores. Native replay additionally requires the database snapshots in the separate research bundle.

```sh
sha256sum -c SHA256SUMS --quiet
mkdir recount
python compare.py baseline larger recount
cmp recount/comparison.csv comparison.csv
cmp recount/paired.csv paired.csv
cmp recount/comparison.json comparison.json
```

The [protocol](D05-model-protocol.md) kept the original settings. Inference ran on the Codex Cloud CPU with two threads and llama-cpp-python 0.3.8. For a fresh 7B run, download both [pinned model shards](D05-7B-weights.json), verify each SHA-256 digest and keep both original filenames in one directory. Use the first shard as the GGUF path in the utility commands.

## Verification review

Both utility blocks reproduced their original CSVs and metrics byte for byte when replayed with recorded responses on fresh B-Flat stores. This covered 56 snapshots per model. The original 7B download verified both weight files separately. The replay command now also checks both files. The revised recount rejects modified costs and mismatched evidence. No published score changed.

The recovery workflows change both the access indicator and the contents of the handoff relative to the active control. Their results alone cannot identify why a reader returned an unknown quarter. The three recovery strategies produced identical reader inputs within each history. The task is informative about retrieval cost, but gives the reader no way to distinguish the three strategies.

## Interpretation

The trials share histories and repeated prompts. Keep them separate when reporting results. Source withdrawal can leave an independently authorized handoff readable. A route change under those conditions does not establish a storage defect. The field-copy calculation in the utility report is a post hoc projection. Independent policy review, replication on a second backend and evidence that repair beats direct reload remain open.

## Reproduction

Use the [experiment setup and run commands](../../../experiments/s160/README.md) and [evaluator documentation](../../../experiments/v2/README.md). Historical patch and ZIP instructions in the reports refer to separate research bundles. This branch already includes the reviewed code. The CSVs preserve the recorded fields with LF line endings. Fresh runs generate new history IDs. Match conditions by their experimental factors.

The repository excludes raw database snapshots, third-party archives, model weights and reviewer ballots from this report directory.
