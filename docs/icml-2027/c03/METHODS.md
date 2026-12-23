# C03 execution and data guide

The fixed local plan is in experiments/s160/reader_diagnostic/PROTOCOL.md. The four file hashes in frozen.sha256 were recorded before the first model evaluation. They cover stimuli, execution, model source and the analysis plan. The analysis implementation, verification code, tests and exploratory response patterns were developed separately. This is an internal development study. No new human judgment, account data or external model API is involved. C01 ballots, C02 decision records and all prior qualification criteria remain separate.

## How the comparison works

For example, the customer disputes one payment at Maple on Monday. The file contains Maple Monday $24, Maple Friday $18 and Elm Friday $63.

| Version | Only change | Matching payments | Expected action |
| --- | --- | ---: | --- |
| Base | None | 1 | Investigate |
| Relevant | Change Friday to Monday on the $18 Maple payment | 2 | Clarify |
| Placebo | Change Friday to Monday on the $63 Elm payment | 1 | Investigate |

There are six date edits and six merchant edits. The three record roles rotate through all six permutations within each edit type. Amounts identify distinct payments. Neither investigator opinions nor the count of matches appears in the evidence. The instructions explicitly explain the rule in the factorial conditions. The reference format reuses the C01 wording. No memory access or withdrawal occurs in C03.

The first digit of a format suffix indicates the assignment. With 0, investigate uses A or work. With 1, investigate uses B or ask. The second digit is 0 for investigate listed first or 1 for clarify listed first. The literal reversal deliberately puts code meaning in conflict with ordinary English. It is a stress test. The neutral mappings are the main output comparison.

Each model has 12 cases × 3 files × 9 formats, plus 18 active controls and 18 cold checks. Only primary evidence rows enter task performance. Active controls test direct instruction following on one request per format and direction, with no file. The 18 repeats clear inference state and cover two files per format. They can reveal instability but cannot certify every cached execution. Repeated evidence is retained for cost accounting only once per logical evaluation.

## Measurement

Each two-message prompt uses the model's own chat template. A and B, and separately work and ask, are all distinct single tokens on both tokenizers. Each evaluation compares the raw next-token scores of the two allowed codes and selects the larger. The runner reuses only a token-identical prefix, discards the unmatched suffix in llama.cpp and recomputes at least the final token. It never appends an earlier action to the context. The logs retain the rendered prompt, tokens, prefix length, both scores and selection. These are constrained preferences, without free-form completion or a measure of calibrated confidence. The original prompt is a wording reference only because the examples and decoding procedure differ from C01 and C02.

The evidence effect is the share choosing clarify after a relevant edit minus the base share. Forward is a correct switch from investigate to clarify. Reverse is the opposite. Placebo effects use the unchanged-target edit. Net relevance subtracts the placebo effect from the relevant effect. Gross switches count either direction. Triple correctness requires the expected actions on all three files. Margin is the clarify logit minus the investigate logit. Margin differences are within a model and format. Raw score scales need not match across models.

Mapping and order effects compare decoded actions on identical evidence. Each family has 36 files with two matched pairs per file for each contrast, or 72 comparisons. The signed difference is the clarify rate at bit 1 minus bit 0. Endpoints in case_metrics.csv share the pair statistic. Never count both endpoints as separate comparisons. The independent cross-check counts each pair once. It also reports corresponding control pairs. A high mapping switch rate may reflect difficulty using the supplied key. An unchanged decoded action can be systematically wrong. A low switch rate on its own is insufficient evidence of task competence.

Intervals are descriptive case bootstrap percentiles. First average the format cells within a case. Resample 12 whole cases 5,000 times with seed 20261223. The 12 complaints are variations on a common structure. Do not treat 720 model evaluations as independent samples or use these intervals as estimates of real bank failure rates. Overall three-file accuracy overweights investigate by design. Use paired results as primary.

The supplemental patterns table classifies each fixed file over its four response keys. It tests for a constant underlying action, a constant raw code or a constant position. Everything else is mixed. This descriptive classification was added after the design lock. It is not a causal attribution of model internals.

## Reproduction

Use Python 3.12 from the repository root or the extracted evidence directory. The offline recount needs only the standard library. Use fresh output directories.

```sh
D=docs/icml-2027/c03
M=experiments.s160.reader_diagnostic
sha256sum -c "$D/frozen.sha256"
python -m zipfile -e "$D/records.zip" runs/c03
python -m "$M.analysis" runs/c03 runs/recount
python -m "$M.crosscheck" runs/c03 runs/recount/summary.json > runs/recount/check.json
python -m "$M.patterns" runs/recount/calls.csv runs/recount/patterns.csv > runs/recount/pattern_counts.txt
diff -ru "$D/tables" runs/recount
python -m pytest -o addopts='' -q tests/test_experiments/test_s160_diagnostic.py
```

For new inference, install llama-cpp-python 0.3.8. The Qwen variable below points to the directory with the two original official Qwen2.5-7B-Instruct Q4_K_M files listed in experiments/s160/reader_diagnostic/weights7.json. PHI points to [Phi-3.5 Mini Instruct Q4_K_M](https://huggingface.co/bartowski/Phi-3.5-mini-instruct-GGUF/blob/6d70da17e749a471ccb62ade694486011a75cda3/Phi-3.5-mini-instruct-Q4_K_M.gguf). The code checks the hashes. Weights are excluded from the evidence package. Qwen ran from transient memory-backed files in the cloud to fit the disk budget. Ordinary local files also work.

```sh
M=experiments.s160.reader_diagnostic
python -m "$M.run" qwen runs/new/qwen "$QWEN"
python -m "$M.run" phi runs/new/phi "$PHI"
python -m "$M.analysis" runs/new runs/new-tables
```

A disjoint prefix or an interrupted run starts with a cleared cache. Verify the archived prefix before resuming. Hardware and library builds can produce small numerical differences. Offline validation checks consistency of the archived evidence. It does not attest to the identity of external reviewers or independently rerun model inference.

## Revision record

During the first regression run, the new package shared a name with the older diagnostic.py module. Two pre-existing replay imports failed. The package was moved to reader_diagnostic and all four frozen content digests were checked unchanged. The digest list now names the corrected paths. Qwen had already loaded the same source under the initial module name. Its run continued without any change to the stimuli, schedule or inference. Phi uses the corrected path.

The pre-push review added offline checks against the archived template digest and exact answer token IDs for each pinned model. Each cold input must have the identical token sequence as its original. These checks do not independently re-tokenize all prompts. The frozen generator, execution code, raw inputs, outputs and published counts are unchanged.
