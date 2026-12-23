# Retrospective check and replication

This review uses archived synthetic development data only. The protocol for future work is in the [study plan](../PLAN.md). The [review](README.md) explains the decision. No C05 cases or held-out human judgments entered this analysis.

From the repository root with Python 3.12 and pytest installed, run the following.

```sh
python -m pytest -o addopts='' -q tests/test_experiments/test_s160_archives.py tests/test_experiments/test_s160_novelty_review.py
python -m experiments.s160.novelty_review > recount-local.json
diff -u docs/icml-2027/novelty/recount.json recount-local.json
```

The archive tests replay C01 and balanced D05 from raw records before checking this derivative result. The review script uses only the corresponding decision CSVs, provisional labels and the eight cases previously flagged in C01. It enumerates every binary block response to test the v5 definition, with the same vetoes, missing-data treatment and weights assumed on both sides.

## How to read the results

C01 contains one pair per complaint and method. For a provisional target, count the action as correct if it equals that target. Split the pair by whether the investigator's assigned opinion matches the target. The active arm has a different target and is excluded. Rereading uses the same permitted input across assignments. With a common agreement probability p across complaints, reweight the observed agreement and conflict fractions as p times the first plus (1 − p) times the second. Each method has a linear accuracy curve. The interior crossover is the p where the two curves intersect strictly between zero and one. A null value means there is no strict reversal.

When both outputs are binary, a pair that follows both opinions contributes +1 to the aligned-minus-conflict count under either label. An opposing pair contributes −1. A constant response contributes zero. This proves the identity and explains why the binary gap remains unchanged under relabeling. The robustness check changes the target and recomputes alignment for each of the eight flagged cases, holding actions fixed. All 256 labelings produce an interior crossing. At equal weights the stale arm outscores rereading in 252 assignments and trails in four. These counts do not represent probabilities or eliminate the need for raters. Interpreting different hypothetical mixtures as a real distribution shift requires additional assumptions.

D05 compares the queue alone in source-only expiry with the never-exposed branch. Classify agreement by the former assigned assessment versus the permitted queue. In the never-exposed condition the assignment is a pairing key alone. Report each runtime separately. The rp and fp paths used Phi, rq and fq used Qwen 1.5B. For Phi the expired queue was correct in 8/8 aligned and 4/8 conflicting assignments versus 5/8 in each never-exposed stratum. Four assignments improved and two deteriorated. Qwen never selected specialist under source-only expiry and scored 4/8 in both strata. Refusals are incorrect and stay in the denominator. They fall outside the binary identity. The adapters shared projections and actions. This is a controlled example with no independent replication.

No contrast here estimates a live incident rate, isolates a causal effect of advice alone or validates the proposed future clearance policy. In D05 a schema-aware detector recognized all 16 coded deliveries in each runtime. A higher queue score cannot negate those exposures.
