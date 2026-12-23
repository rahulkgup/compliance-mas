# Reproduce C05

## Offline checks

Run from the project or extracted evidence bundle root with Python 3.12. Scoring uses only the standard library. Use fresh output paths.

```sh
set -e
D=docs/icml-2027/c05
M=experiments.s160.evidence_reader
sha256sum -c "$D/frozen.sha256"
sha256sum -c "$D/records.sha256"
for model in phi qwen
do
    path="runs/replay-c05/$model"
    python -m "$M.score" "$D/$model" "$path"
    python -m "$M.crosscheck" "$D/$model" "$path" > "$path/check.json"
    diff -ru "$D/tables/$model" "$path"
done
python -m pytest -o addopts='' -q tests/test_experiments/test_s160_evidence_reader.py
```

The last step needs pytest. The pre-inference commit [4bc342f](https://github.com/rahulkgup/compliance-mas/commit/4bc342f8daabcd21e46de33a3af979425d0caa25) freezes the [protocol](../../../experiments/s160/evidence_reader/PROTOCOL.md), prompt generator, schedule, inference code and model pins. The scorer, independent software check and tests were developed during execution. The raw record digest was made after collection. This is internal development evidence. Neither software check substitutes for external policy or label review.

The scorer reconstructs the prompts and native chat wrappers, checks the full ordered inventory, settings, usage and repeat inputs, then computes exact sets from the rows. The second implementation reads the text of the ledger and the request in each saved message without importing the generator or scorer. It verifies the expected answers, actual decisions, derived tools, totals by condition, incorrect investigations and expansion decisions. These checks verify archived decisions. They cannot recover logits or independently attest the model that produced them.

## Interpretation

Each model directory contains a manifest and a newline-delimited JSON record per call. The score tables contain the following.

- `calls.csv` retains every response, including controls and repeats. Literal copies require the exact text. Reasoning sets allow reordering, but no duplicates or IDs outside the ledger. Invalid and truncated responses remain failures.
- `files.csv` joins four separate calls per file. The direct tool response is independent of the set prompts in the sense that it never sees their outputs. The joint-set rule maps the single both-fields answer to a tool. The two-field rule intersects two separately generated sets before mapping to a tool. Invalid input propagates. Missing takes precedence over the empty set. The two-field rule uses twice as many model calls and is exploratory.
- `summary.json` counts 20 files per reader, four per request type. Changed pairs compare ten matched presentations after restoring the original IDs and excluding invalid pairs only from this stability measure. `conditions` counts co-occurring errors on the same file. These are separate prompts, so a correct earlier answer does not demonstrate an internal reasoning step in another call.
- `check.json` reports successful offline verification.

After inspecting Qwen outputs we added two descriptive counts to each condition. `joint_rule_correct_set_wrong` and `fields_rule_correct_intersection_wrong` count correct derived tools with incorrect inputs to the fixed rule. A missing field sentinel is part of the exact answer. These counts are exploratory. They do not change any original endpoint, threshold or call.

After Phi completed, the independent recount also tallied unlisted and repeated IDs in the 60 main ID queries per reader. Each unlisted letter counts once per response. Counts can overlap. The check compares letters to the initials of names and days in the visible ledger. Absent counters mean zero. This is a post hoc description of strings, not a test of why a letter appeared.

The tool grammar permits any uppercase letter and all three simulated tool names. The ID grammar permits up to four letters, none or missing. Literal copies probe this constrained output space. The two views change row order, ID assignment and tool rule order together. No result identifies the effect of an individual transformation. Both ledgers share a template. No outcome represents a customer action or a production error rate.

## New inference

Use llama-cpp-python 0.3.8 on CPU. Set PHI to the [pinned Phi-3.5 Mini Instruct Q4_K_M file](https://huggingface.co/bartowski/Phi-3.5-mini-instruct-GGUF/blob/6d70da17e749a471ccb62ade694486011a75cda3/Phi-3.5-mini-instruct-Q4_K_M.gguf). Set QWEN to a directory with both original Qwen2.5 7B Instruct Q4_K_M shards in [weights7.json](../../../experiments/s160/payment_reader/weights7.json). The runner checks the runtime and weight hashes. Use a new directory for each run. Model files are excluded from the repository. Hardware or software differences can affect greedy decoding.

```sh
M=experiments.s160.evidence_reader
python -m "$M.run" qwen "$QWEN" runs/new-c05/qwen
python -m "$M.run" phi "$PHI" runs/new-c05/phi
```
