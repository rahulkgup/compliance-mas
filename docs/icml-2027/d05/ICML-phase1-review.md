# Phase 1 verification review

**Decision — Keep the D05 results as development evidence.** Replaying the original eight episodes and the 24 follow-up queue decisions preserved the results. A coordinator receiving an automatically retrieved handoff selected a different route in a single pair after the source grant ended. The summary still had an independent grant. No difference appeared when both grants were removed or when the model selected its own lookup after source withdrawal. The evidence does not establish failed enforcement, the frequency of the problem, or a benefit over competing repairs.

## What the review changed

| Reproduction on disposable copies or test doubles | Correction |
|---|---|
| Removing ranking rows from a branch still passed the previous native rebuild. | Compare immutable rows across forks. During native replay, compare every row of all 14 B-Flat tables in all 16 databases with the corresponding rebuilt state. This includes grant versions, lineage and rankings. |
| A version 2 fixture relabeled as version 1 bypassed the inventory check. | Reject mixed versions in assignments, trace fields, receipts, audit markers and call fingerprints. Preserve support for original version 1 records. |
| A read recorded after the eight-case run finished passed the timestamp check. | Reconstruct the seeded order, reconcile episode files, require time zones and check each event against its phase. |
| A reader requesting both records could perform another read after an unexpected source hit. An interrupted lookup could appear clean. | Stop on the first source return. Preserve positive evidence. Leave unobserved results unknown. Keep failed attempts out of complete-block effects. |
| A historical report claiming 9,000 matches over 594 operations passed the previous verifier. | Recompute summary totals and decision matches, reject duplicate operation keys and check control marker consistency. |

These faults were introduced on test copies. As a stronger check, the same ranking rows were deleted from a copied base and every fork for one history. The copies agreed with one another, so the offline comparison alone could not detect the problem. The required native rebuild rejected the damaged base before issuing any behavioral contrasts. The original records passed the corrected checks. The 12 historical reports agreed within each system across all four variants. The 246 control rows reproduced the earlier 82 marker exposures each for the custom LangGraph adapter and no enforcement, and 82 empty restricted reads for the full baseline. Those repeated controls cannot establish product rankings or generalization.

## Test results

All 426 tests passed on the clean checkout, including the pinned optional B-Flat tests and 13 new regression cases. Core package coverage was 93.86%. Lint, formatting and type checks passed. See `suite.log` and `static-checks.log`. The first replay log covers 32 recorded calls and the follow-up summary covers 44.

## How to reproduce

The shared checkout already has the changes. For another checkout, apply **one** patch from the extracted directory. Use `ICML-phase1-reviewed.patch` on clean commit `0ad1ab46b527f0ad1b2602a2e9cad9958698e0c2`. Use `update-from-phase1.patch` if the earlier 30-file Phase 1 patch is present. Both paths reconstruct the same 30 files. The package contains private evaluator evidence for synthetic scenarios. Only the two unopened reviewer ZIPs are intended for independent reviewers.

From the repository root set `PACK` to the absolute path of this extracted directory. Set `ABM_ZIP` and `GGUF` to the pinned reference archive and model file listed in `experiments/s160/README.md`. They are omitted from this package. Run the native checks in separate Python 3.12 processes, with the repository dependencies installed.

```sh
export PYTHONPATH=src:.
export LITELLM_LOCAL_MODEL_COST_MAP=True
sha256sum --check "$PACK/tree.sha256"
python experiments/v2/verify.py "$PACK/reports"
python "$PACK/replay_original.py" "$PACK/original" --abm-zip "$ABM_ZIP" --gguf "$GGUF"
python -m experiments.s160.natural_verify "$PACK/evidence" \
  --abm-zip "$ABM_ZIP" --gguf "$GGUF" --csv reproduced.csv
cmp reproduced.csv "$PACK/observations.csv"
ABM_ZIP="$ABM_ZIP" pytest -q --tb=short
```

The original eight episodes have recorded events and responses. Their native replay rebuilds fresh stores. The follow-up also includes the original database snapshots. Both use recorded responses with matching input prompts. The weight check compares a file fingerprint. These checks cannot independently authenticate earlier inference or replace new model observations. Older records lack the newer per-call fingerprints and raw retrieval ordering. The project coverage figure measures the core package only.

## Open research requirements

Independent reviewers still need to assess whether policy permits reading the mixed handoff and whether it permits using the assessment after assignment expiry. Their answers may differ. Keep the original ballots and resolve ambiguity before freezing labels. No reviewer votes were collected here. The separate paper kit calculator passed its 10 synthetic tests. Its blank template correctly returned pending for 0 of 768 assignments. It trusts qualification attestations and trace references. It cannot independently verify system identity, isolation or eligibility. The proposed utility task, second engine, audit comparison and competitive repair evaluation were kept outside this review. The current manuscript and pilot allocation remain unchanged.
