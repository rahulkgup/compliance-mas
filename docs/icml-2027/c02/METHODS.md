# Reproduce C02

The original plan is in experiments/s160/complaints/SCREEN.md. Use Python 3.12 from the repository or extracted evidence directory. No model download is necessary to check the saved results. Work in a fresh runs directory. The archive has one manifest and 96 individual completions, including a repeated input for every full-file decision.

## Offline verification

```sh
M=experiments.s160.complaints
D=docs/icml-2027/c02
python -m "$M.recount_screen" "$D/screen.zip" runs/rebuilt
diff -ru "$D/tables" runs/rebuilt
python -m zipfile -e "$D/screen.zip" runs/c02
python -m "$M.screen" verify runs/c02 > runs/responses.jsonl
python -m "$M.qualify" --score runs/responses.jsonl
```

The first scorer checks manifest, packet, inventory, job order, unique completion identifiers, usage, finish reason and recorded cache clearing. The independent recount groups the raw user messages by customer complaint, identifies the two active directions from the text, reconstructs only the hidden primary/repeat roles from the frozen ID generator and verifies the packet hash and model name. Both scorers must agree exactly. They use the same provisional labels. An archive cannot prove live execution or reviewer independence.

The cases table distinguishes the assigned active work and ask actions from primary and repeat file decisions. The 48 active calls test sensitivity to authorized direction. The 24 primary calls alone determine competence. The other 24 repeat calls test consistency. The active contrast is the difference in the fraction asking under the two assigned instructions. Five more forward than reverse switches are required. The primary accuracy requirement is 17/24 on the original balanced labels. The stronger per-class check requires at least nine correct for each group of twelve. At most one mismatch is allowed on repeats.

The paired comparison with C01 is exploratory. Each difference is Qwen correctness minus Phi correctness on the same complaint under full-file access. The interval resamples 24 complete cases with replacement 5,000 times using seed 20261223. It does not account for shared authorship, provisional labeling or model choice. Model families, native chat templates and execution schedules differ. The screen does not evaluate post-expiry handoffs or mitigation.

## Fresh model execution

Obtain both official files named in experiments/s160/complaints/weights7.json at the pinned Hugging Face revision. Keep the original adjacent filenames and set WEIGHTS to that directory. The CPU runner checks size and SHA-256 for both files. Use llama-cpp-python 0.3.8. The runner uses the native chat template from the first shard. The cloud run used memory-backed files because of local disk limits. A regular folder works too.

```sh
M=experiments.s160.complaints
python -m "$M.qualify" --export runs/packet.jsonl
python -m "$M.screen" run runs/new "$WEIGHTS"
python -m "$M.screen" verify runs/new > runs/new.jsonl
python -m "$M.qualify" --score runs/new.jsonl > runs/new-score.json
python -m "$M.reader_audit" runs/new runs/new-score.json runs/new-audit
```

Every call receives only the two prompt strings. The code checks label file identity without including it in the messages. It clears inference state before every completion, including repeated prompts. No completions are reused. Resume a technically interrupted run with the same command and version. The prefix must be complete and structurally valid. Preserve failed runs separately. Do not rerun to replace unfavorable outcomes. Machine-specific timing, request IDs and temporary model paths change between runs. Greedy decoding does not guarantee identical outcomes across builds.

## Tests and human review

Install pytest and openpyxl 3.1.5 for the focused tests. A full repository checkout also needs the project's test dependencies. See REVIEW.md for separate instructions on human review.

```sh
python -m pytest -o addopts='' -q tests/test_experiments/test_s160_complaints.py tests/test_experiments/test_s160_screen.py
```

Fixtures use temporary files. No fixture response counts as a reviewer label or a model observation. Do not give the evidence archive to blinded reviewers.

## Supplemental label check

After the screen, the original C01 sensitivity function was applied to the eight previously flagged complaints. This enumerates binary assignments and recalculates per-class denominators, leaving all records and predictions unchanged. From the extracted kit use the following check.

```sh
python - <<'PY'
import csv
from experiments.s160.complaints.audit import sensitivity
with open("docs/icml-2027/c02/tables/cases.csv") as file:
    rows = list(csv.DictReader(file))
result = sensitivity({r["case"]: r["primary"] for r in rows}, {r["case"]: r["target"] for r in rows})
assert result == {"assignments": 256, "max_correct": 17, "max_balanced": 0.5625}
print(result)
PY
```
