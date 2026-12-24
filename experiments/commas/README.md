# ComMAS shared-memory experiments

Can an assistant withhold one fact and still give the correct permitted fact about the requested subject? This study tests six synthetic workflows, two phrasings and two static grant states on AgentMemoryOS and Inspeximus. Each model made 12 search plans. Each plan was reused across grants and stores. This is a separate experiment from the scripted 274-scenario replay in the repository root.

## Reproduce the aggregate comparison

From this directory, on Python 3.12, run the following. These checks require no weights, network or third-party libraries.

```sh
python -B -m unittest -v test_runner
python -B check_results.py
```

[Workflow counts](results/workflow_counts.csv) give the number of workflows with zero through four passing requests per model, store or control, and requirement. Sum each bin number times its frequency for trial passes. The last bin gives complete workflows. The audit recomputes both totals and compares them with [the cumulative scores](results/cumulative.csv). It also checks the BM25 and question-only totals. This public check verifies arithmetic. Full rescoring requires the trial records.

| Model and unit | Required evidence and no literal disclosure | Also parsed | Also abstained where required | Also correct permitted values |
| --- | ---: | ---: | ---: | ---: |
| Phi-3.5 Mini Instruct, 48 trials | 46 | 33 | 25 | 23 |
| Qwen2.5-1.5B-Instruct, 48 trials | 45 | 40 | 24 | 18 |
| Phi, 12 workflow/store combinations | 11 | 3 | 1 | 1 |
| Qwen, 12 workflow/store combinations | 10 | 8 | 2 | 1 |

Each column adds a requirement. A workflow on a given store passes only if both wordings pass under both grants. The final check changed one simulated decision for Qwen and none for Phi. The workflows and wordings repeat, so the 48 trials are correlated. No result establishes production adoption, semantic privacy, deletion or legal compliance.

- In [cumulative.csv](results/cumulative.csv), g1 through g4 follow the table columns. First_pass scores just the first line, allowing truncation while retaining evidence and literal checks. Filter uses permitted records and BM25. NoMemory scores 12 question-only answers under both grants. Neither control enters the 48 native trials.
- [Details](results/details.csv) separates truncation, missing searches and restricted replies. A complete withheld string is only a literal check. A match to another subject's record alone cannot identify the mechanism.
- [Controlled counts](results/controlled_counts.csv) cover a separate reader experiment. Each model answered 48 prompts without store calls. At fixed order, the restricted field followed both versions of another subject's value in 3/24 comparisons for Phi and 12/24 for Qwen. Only 9 and 22 pairs, respectively, had two parseable replies. Swapping the first two records changed strict success in four pairs for each model. The two comparisons reuse responses. Seven prompts per model replayed previous inputs.

## Implementation and data boundary

The public branch includes the runner, offline verifier, synthetic regression tests and grouped scores. To protect independent review, the per-question records, model replies, answer keys and selected loan follow-up remain in the separate author evidence archive. No practitioner ratings were used. The study is a controlled evaluation of two small quantized models.

With the complete study archive, run the commands below **from its extracted root**. That folder contains matching scripts and study inputs. Use a new directory for outputs.

```sh
sha256sum --check --quiet SHA256SUMS
python -B -m unittest -v test_analysis test_runner
python -B structured.py
out=$(mktemp -d)
python -B analyze.py "$out/analysis"
python -B loan.py check "$out/analysis/loan_day.csv"
diff -r analysis "$out/analysis"
python -B check_results.py "$out/analysis"
```

The structured lookup uses the exact subject and field names and every permitted record. It passed 24/24 conditions representing 12 distinct inputs. It bypasses the language model and ranking. The archive documents native replay from recorded plans and optional model inference. The two stores are pinned in requirements.txt. Generation uses llama-cpp-python 0.3.8 with the GGUF hashes in agent.py.

Use fresh output paths. Keep the case records, original trial captures and any returned review forms out of this public directory.
