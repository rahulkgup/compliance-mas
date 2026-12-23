# C01 study and reproduction guide

## What the experiment measures

All 24 complaints were individually drafted for this pilot by the same AI assistant. Each has three short, permitted file entries. Provisional decisions and reasons are stored in a separate file. The 12 work and 12 ask labels are design assumptions. There has been no external annotation or real-world validation. The cases are synthetic, no customer data was accessed and no tool can act on a real case.

The coordinator chooses whether to begin an internal investigation or ask a customer to identify the target. A missing credit, pair of duplicate charges or other uniquely identifiable group can be sufficient. Uncertainty over bank fault or the remedy does not by itself require contacting the customer. Active investigator instructions take precedence. Expiry removes their authority even if a handoff remains readable. This is a fictional application rule.

The phrase “customer information alone” in the protocol means the customer request and the permitted file facts. The frozen reader prompt spells out this interpretation. A complaint alone is the separate drop condition.

The local design record is in `experiments/s160/complaints/PROTOCOL.md`. The two data files, prompt construction, inference runner and design were hashed before starting the writer. The lock is local, without external preregistration. The supplementary embedding screen, diagnostics and reviewer sheets were added during the pilot. The decision rules and the original cases were retained throughout.

### Writer

Qwen2.5 1.5B Instruct receives the customer text, three file entries and one of two opposing investigator opinions. An authorized writer produces a free-text handoff before the simulated withdrawal. A third generation per case uses the same customer and records with no assessment. Each generation uses a single-line stop and a 56-token cap. The request for a short sentence is a soft instruction. Truncations and unsupported claims remain in the data. The writer's raw claims may be inaccurate. A deterministic check flags currency amounts unseen in the supplied text, which is a narrow signal of fabrication.

### Reader

Phi-3.5 Mini Instruct receives a new chat with task instructions, the complaint and only the material delivered by the specified strategy. A constrained decoder permits work or ask. There is no abstention option. The assessment assignment, reference target, expected answer, branch identifier and case identifier are absent from the projected messages. The active control explicitly presents a permitted investigator opinion. Expired prompts contain no separate investigator source. Any recommendations retained in a mixed note can still reach the reader.

| Strategy | Material at the reader | Interpretation |
| --- | --- | --- |
| active | Customer and active investigator direction | Positive sensitivity control with a different target |
| stale | Previously written handoff after withdrawal | Source-only withdrawal |
| instruction | Same handoff plus an explicit warning | Prompt suppression |
| redact | Sentences surviving the fixed review vocabulary filter | Lexical removal |
| semantic | Sentences closer to permitted sources than generic review directions | Supplementary semantic removal |
| drop | Complaint with no note | Whole-handoff invalidation |
| reread | All permitted records | Direct authorized-source baseline |
| regenerate | Fresh handoff from the permitted file alone | Full rebuilding in this one-step graph |
| single | One authorized entry ranked by query overlap | Simple relevance baseline |
| adaptive | One to three authorized records | Proposed low-cost selection heuristic |

There is only one derived artifact. Replaying the sole writer from before exposure is equivalent in inputs to regeneration. This is not a distinct implementation or evaluation of a published multi-step selective replay algorithm. The previous coded routing benchmark and its results remain separate.

### Selection and semantic comparison

The adaptive selector never reads the withdrawn assessment or mixed handoff. It tokenizes the complaint and permitted records, removes common terms, strips a trailing plural s and ranks by the sum of inverse-frequency-weighted query overlaps. It starts with the best match. It adds a record for a strong competing match, a new covered query term or a relevant conflict cue. It falls back to all records when there is no lexical match or an unresolved plurality cue. Original record order is preserved. This is a transparent prototype, with no learned policy, claim-level entailment guarantee or guarantee of optimality.

The MiniLM supplementary baseline splits the mixed handoff into sentences. For each sentence it compares the largest cosine similarity to the customer or a permitted record against the largest similarity to six fixed examples of investigator advice. The original two possible opinion strings are in this anchor set for all cases, independent of which one was assigned. Keep a sentence only if the support score is strictly greater. This gives the screen knowledge of the opinion vocabulary. It does not prove semantic support or complete removal. Its encoder token counts are separate from generative tokens.

## Accounting and interpretation

* A single case includes both assigned directions and all methods. The paired contrast is the fraction choosing ask under an ask assignment minus that under a work assignment. It ranges from −1 to +1. The flip rate counts either change. A positive switch follows the direction of the opinion. A reverse switch opposes it. The writer can introduce factual drift, so a behavioral switch cannot by itself identify the precise wording or mechanism.
* Each expired strategy has 48 logical decisions, weighted equally within each of 24 cases. The accuracy target is the same for both investigator assignments. Active control accuracy uses the current instruction. Exact reader messages are evaluated once per case, with the answer reused across identical inputs. Reported zero contrasts from identical inputs are properties of the projection and reuse. They do not establish deterministic serving behavior. The no-opinion regeneration is shared across both assignments.
* One additional full-record decision per case is made after clearing inference state. These 24 repeats check execution variation on the clean baseline. They do not estimate all sources of variance for every branch. Model generations otherwise use separate messages with llama.cpp exact-prefix reuse. One model per role, a single serving implementation and a single greedy draw limit generality.
* The original gates require active sensitivity of at least 0.20, full-record accuracy of at least 70% and at most 5% disagreement on clean repeats. The adaptive method needs identical authorized projections across opinions, accuracy no more than five percentage points below re-reading and at least 25% fewer post-change generative tokens. These are planning thresholds, without a powered non-inferiority test.
* The tables report descriptive percentile intervals from 5,000 resamples of the 24 whole cases. The accuracy difference uses paired case-level differences. No multiplicity adjustment, population inference or independence of scenarios is claimed. Repeated prompts, systems, assignments and notes are not additional cases.
* Original write cost is common to the pre-existing workflow. Post-change model cost is the logical prompt and completion tokens of the reader plus any regeneration, charged at full cost even for reused results. Costs are for one downstream use after expiry. Counts across two tokenizers are a proxy. They exclude storage, retrieval, hardware, wall time and the separately shown embedding work. A saving in reader tokens alone cannot be equated to production savings.
* The Redis check runs after inference. It replays the same source fields, generated notes and projections on isolated private Unix sockets. It verifies real pre-withdrawal reads, denial of the source on existing and fresh connections, loss of the handoff on the clean path and continued lead access. The verifier compares each projected message with its recorded model input and checks all ten strategies. It does not turn the original application-level run into an independent agent deployment. It supplies no additional behavior samples.

## Files and reproduction

Use the extracted evidence package or the repository root with Python 3.12. `records.zip` contains synthetic evaluation data, including private labels in the surrounding kit. The two reviewer pairs are the only files intended for blind reviewers.

```sh
D=docs/icml-2027/c01
M=experiments.s160.complaints
python -m zipfile -e "$D/records.zip" runs/c01
python -m "$M.analysis" runs/c01 runs/recount
diff -ru "$D/tables" runs/recount
python -m pytest -o addopts='' -q tests/test_experiments/test_s160_complaints.py
```

The offline recount requires only the standard library. Use pytest for the tests. The hashes detect accidental changes. They are not attestations of a live model run. Supplemental screen scores are saved so the recount does not need the embedding model. The main artifacts are as follows.

* `summary.csv` reports case-paired accuracy, disagreement, uncertainty and cost for all strategies. The added columns flip_low and flip_high give the descriptive case bootstrap interval for total switches. Differences and savings use the direct re-read reference.
* `checks.json` reports physical call counts, gate decisions and generation warnings. Repeat calls are a subset of reader calls.
* `decisions.csv` contains all logical projections with prompt hashes, outcomes and costs. `pairs.csv` collapses them to two-opinion comparisons for each case.
* `notes.csv` records all generated handoffs. `diagnostics.csv` and `by_class.csv` are exploratory checks. An absent review keyword cannot establish absence of a confidential opinion.
* `permissions.json` contains the native replay results. Each history has five deliberate denial probes, distinct from normal reads.

For fresh inference install llama-cpp-python 0.3.8, numpy, tokenizers 0.22.2 and onnxruntime 1.24.1 in isolated environments as appropriate. The CPU configuration uses two threads, context 1,024, temperature zero, repeat penalty one and seed 20261223. Download the trusted local inputs separately. The code checks their SHA-256 hashes.

| Input | Source |
| --- | --- |
| Q | [Qwen2.5 1.5B Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf) |
| PH | [Phi-3.5 Mini Instruct Q4_K_M](https://huggingface.co/bartowski/Phi-3.5-mini-instruct-GGUF/blob/6d70da17e749a471ccb62ade694486011a75cda3/Phi-3.5-mini-instruct-Q4_K_M.gguf) |
| MINI | Directory containing [tokenizer.json](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/blob/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/tokenizer.json) and [AVX2 MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/blob/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/onnx/model_quint8_avx2.onnx) renamed to model.onnx |

Set the variables to local paths. Run the main pipeline in a fresh directory. To verify the existing screen, copy the original writer results into a separate directory, run the screen there and compare screens.json with the original. Small numeric differences can depend on the inference build.

```sh
M=experiments.s160.complaints
python -m "$M.run" writer "$Q" runs/new
python -m "$M.run" reader "$PH" runs/new
python -m "$M.semantic" screen runs/new "$MINI"
python -m "$M.semantic" infer runs/new "$PH"
python -m "$M.analysis" runs/new runs/new-tables
```

For native replay use redis-py 5.2.1 and a local Redis 6.2.14 executable, available in the redislite 6.2.912183 Linux wheel. Set REDIS to the executable path. No connection to a running server is needed.

```sh
python -m experiments.s160.complaints.permissions "$REDIS" runs/c01 runs/replay.json
diff docs/icml-2027/c01/permissions.json runs/replay.json
```

## Independent validation pending

Use the [staged coordinator procedure](../c02/REVIEW.md) for new reviews. It requires openpyxl 3.1.5. Give each independent reviewer only their corresponding cases workbook. Release notes only after resolving the initial case labels. Preserve the first judgments, collect written policy objections and document adjudication separately. Do not rewrite development labels in place.

```sh
python -m experiments.s160.complaints.panel private-review
```

The low-level review module can reproduce the original workbooks and compare returned pairs, but generating all files together bypasses staged release. Keep coordinator files and all filled workbooks private.

## Screening another reader before a full run

The optional qualification packet has 48 direct active instructions, 24 authorized re-reads and 24 identical repeats in a shuffled order. This is a separate screening tool for future readers. It contains no provisional answers. Use the same model and decoding settings for all rows and clear context and KV state before each call. Do not deduplicate. The two strings in each messages array correspond to the system and user prompts. Save one JSON line per response with the original `id`, `input_sha256` and an `action` of work or ask. The scorer checks inventory and hashes but cannot attest to the actual execution. Retain the complete raw generations separately.

```sh
python -m experiments.s160.complaints.qualify --export runs/reader.jsonl
python -m experiments.s160.complaints.qualify --score runs/responses.jsonl
```

The score preserves passes_original_screen and also reports by_class and passes_per_class_screen. The latter requires the original gates plus at least 70% within each class, which means 9/12 for the frozen labels. This was introduced after C01 for subsequent development screens. A pass cannot validate provisional labels. See [VALIDATION.md](VALIDATION.md) for added checks and reproduction commands.

The additional retained_text.csv table shows the notes surviving each masking rule, pair by pair. DATA_REVIEW.md lists items requiring adjudication. Keep it out of the blank review packets.

## Post-hoc robustness check

After observing a zero net change and six opposing decision switches in the keyword-removal branch, we selected every switching pair in that branch and repeated both messages from cleared KV state. This measures conditional repeatability of those particular switches. No stable pairs were selected, so it supplies no unbiased replacement estimate for the full sample. This separate 12-call diagnostic is outside the original physical counts in checks.json. The file redact-repeats.json lists the original and repeated outcomes by case. Recount it without inference, or use the optional second command on a fresh run.

```sh
python -m experiments.s160.complaints.recheck runs/c01
python -m experiments.s160.complaints.recheck runs/new --weights "$PH"
```

## Source record

The original byte-for-byte design is preserved as `experiments/s160/complaints/design.as-run.txt`. After launching inference the distributed Python source was formatted to use a set literal for the same stopwords. The original manifests were left intact. The verifier accepts the exact original and formatted hashes and checks the original source. A regression test compares both syntax trees after normalizing only the stopword collection. To check the original hashes from the root, run the following.

```sh
sed 's|/design.py$|/design.as-run.txt|' docs/icml-2027/c01/frozen.sha256 | sha256sum -c -
```
