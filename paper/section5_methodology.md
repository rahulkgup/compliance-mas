# Section 5 Methodology

## 5.1 Experimental Setup

We evaluate ComplianceMAS on the benchmark scenarios stored in `bench/scenarios/`. At the current Week 7 stage, the Student E experiment set contains 141 validated scenarios covering healthcare, finance, legal, HR, and cross-domain settings. Each scenario includes the agents involved, their roles, a sequence of memory operations, the expected decision at each step, and a minimum audit threshold through `audit_entries_min`.

All scenarios are run through the benchmark runner in `experiments/run.py`. Each run produces three main outputs: `results.json` for detailed scenario outcomes, `summary.csv` for scenario-level pass and fail status, and `audit.jsonl` with `audit.db` for the audit trail and indexed audit records.

## 5.2 Baselines

We compare three main baselines. The `none` baseline turns off PII enforcement, RBAC, and TTL. The `rbac` baseline enables RBAC but leaves PII and TTL off. The `full` baseline enables all three together. These settings are defined in `experiments/baselines.py` and are meant to show how system behavior changes as stronger compliance controls are added.

## 5.3 Ablation Configurations

In addition to the main baselines, we evaluate the ablations defined in `experiments/ablations.py`: `ablation_no_pii`, `ablation_no_rbac`, `ablation_no_ttl`, and `ablation_no_audit`. In the current Student E implementation, `ablation_no_audit` does not remove audit logging itself. Instead, it skips the end-of-run audit-chain verification step. That interpretation is closer to the project charter wording of "no hash-chain verification" than completely turning off audit logs.

## 5.4 Metrics

The main metrics we report are compliance pass rate, operation-level match rate, audit validity, and scenario-level task completion as recorded in `summary.csv`. In the full paper, we also plan to include PII leak rate, access violation rate, retention violation rate, deletion completeness, and latency and token overhead. Since this is still a Week 7 draft, the numerical values are left as placeholders for now and will be filled in after the Week 8 experiment runs.

## 5.5 Letta Adapter Evaluation

To compare ComplianceMAS against an external memory platform, we implement a Letta adapter in `experiments/adapters/letta_adapter.py`. The adapter exposes a `BaseMemoryAdapter` interface with `store`, `retrieve`, `share`, `delete`, `forget_user`, and `close`, so that the benchmark executor can interact with Letta through the same general interface used for ComplianceMAS experiments.

The current adapter is intentionally simple. Private memories are stored as Letta archival passages for the owning agent. Shared memories are stored in a dedicated adapter-managed shared agent space. During retrieval, those stored items are reconstructed into ComplianceMAS `MemoryRecord` objects. The goal here is not to rebuild all of ComplianceMAS inside Letta. The goal is to create a usable comparison point and see which benchmark requirements are naturally supported by an outside memory platform and which ones still need extra logic.

## 5.6 Reporting Conventions

The tables below are placeholders for now and will be filled once the Week 8 experiment results are finalized.

### Table 1. Main Benchmark Results

**TBD**

### Table 2. Ablation Results

**TBD**

### Table 3. External System Comparison

**TBD**
