# D05 financial export studies

These development studies use synthetic account exports, Qwen2.5-1.5B-Instruct Q4_K_M and the B-Flat v2 reference implementation. A temporary assignment permits the coordinator to use a reviewer's assessment. When the assignment ends, the policy requires the coordinator to ignore that assessment. Separate grants govern access to the source and handoff.

| Study | Finding | Evidence |
| --- | --- | --- |
| Initial lookup | The agent skipped the handoff. Supplying a planted handoff directly changed routing in a separate diagnostic. | [Report](ICML-s160-report.md) · [8 base decisions](ICML-s160-results.csv) |
| Model-written handoff | After source withdrawal, automatic retrieval delivered the separately authorized handoff and routing differed in one matched pair. The agent-selected lookup skipped the handoff. | [Report](s160-natural-findings.pdf) · [24 decisions](s160-natural-results.csv) |
| Keeping the requested quarter | Direct reload, pruning and reconstruction each delivered the correct quarter in all eight histories. Each yielded zero complete exports. Direct reload required the fewest operations of the three. | [Report](D05-financial-utility.pdf) · [48 decisions](D05-financial-utility.csv) · [Metrics](D05-financial-utility.json) |

The [Phase 1 verification review](ICML-phase1-review.md) predates the utility experiment. It describes checks on the earlier evidence and the 426-test revision. The subsequent utility revision passed 436 repository tests, including the optional B-Flat tests. The core package coverage was 93.86%.

## Interpretation

The trials share histories and repeated prompts. Keep them separate when reporting results. Source withdrawal can leave an independently authorized handoff readable. A route change under those conditions does not establish a storage defect. The field-copy calculation in the utility report is a post hoc projection. Independent policy review, replication on a second backend and evidence that repair beats direct reload remain open.

## Reproduction

Use the [experiment setup and run commands](../../../experiments/s160/README.md) and [evaluator documentation](../../../experiments/v2/README.md). Historical patch and ZIP instructions in the reports refer to separate research bundles. This branch already includes the reviewed code. The CSVs preserve the recorded fields with LF line endings. Fresh runs generate new history IDs. Match conditions by their experimental factors.

The repository excludes raw database snapshots, third-party archives, model weights and reviewer ballots from this report directory. The linked results cover only the completed 1.5B experiments.
