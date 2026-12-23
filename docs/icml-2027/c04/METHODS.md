# Reproduce C04

Use Python 3.12 in the project root or extracted evidence bundle. The scorer, independent recount and integrity checks do not need model weights, network access or inference libraries. Use a fresh output directory.

```sh
D=docs/icml-2027/c04
M=experiments.s160.payment_reader
sha256sum -c "$D/frozen.sha256"
python -m "$M.score" "$D/phi" runs/c04-replay
python -m "$M.crosscheck" "$D/phi" runs/c04-replay > runs/c04-replay/check.json
diff -ru "$D/tables" runs/c04-replay
python -m pytest -q -o addopts='' tests/test_experiments/test_s160_payment_reader.py
```

The last command needs pytest. The file frozen.sha256 covers the local pre-run protocol, generator, runner and Qwen model specification. Scoring and tests were implemented separately during execution. The development criteria were defined in the protocol before inference. This is an internal development screen. There is no external registration or independent human labeling of these two designs.

## New inference

Use llama-cpp-python 0.3.8. Supply the [Phi-3.5 Mini Instruct Q4_K_M file](https://huggingface.co/bartowski/Phi-3.5-mini-instruct-GGUF/blob/6d70da17e749a471ccb62ade694486011a75cda3/Phi-3.5-mini-instruct-Q4_K_M.gguf). A separate Qwen replication expects a directory with both original shards named in weights7.json. The runner checks SHA-256 and refuses an existing output directory. No model is included in the package.

```sh
M=experiments.s160.payment_reader
python -m "$M.run" phi "$PHI" runs/new-phi
python -m "$M.score" runs/new-phi runs/new-phi-results
python -m "$M.crosscheck" runs/new-phi runs/new-phi-results
# Optional separate replication
python -m "$M.run" qwen "$QWEN" runs/new-qwen
```

## Interpretation

Each main observation is a grammar-constrained generated string. Only format is constrained. Any capital letter is syntactically possible. The evaluator rejects unknown and repeated identifiers. It maps extraction sets to three actions. A lookup requests further internal information. Clarification asks the customer which payment. Investigation requires its exact identifier. Unknown, truncated and invalid outputs count as failures. No tool is executed outside this simulated exercise.

The standalone crosscheck parses the customer request and ledger directly from messages. It independently computes match sets, tool choices and per-arm main counts using no generator or scorer imports. The agreement check is software verification only. The two implementations encode the same proposed rule. Neither check establishes its appropriateness for a real bank.

The 24 main inputs per arm share two customer requests. Each world has six observations. The paired edit denominator is six. Reversal and ID changes each have eight matched comparisons. Decode renamed identifiers to original identities before comparing proposed actions. Exclude invalid pairs from valid-action instability and retain failures in accuracy and all-case counts. Interpret error categories separately because some overlap. The two cold calls per arm test selected inputs only. Zero-temperature executions can vary across software or hardware. The replay verifies consistency of the archived decisions with the scorer. It cannot establish model provenance independently of the run manifest or regenerate logits offline.
