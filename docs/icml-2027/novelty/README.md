# ICML novelty review before C05

## Decision on December 23, 2026

> Keep Datasets, Evaluations and Benchmarks as the lead option. Retire the claim that the proposed score is new. The strongest remaining question is whether testing a real withdrawal changes which financial workflows an auditor would clear.

The [ICML reviewer instructions](https://icml.cc/Conferences/2027/ReviewerInstructions) recognize a more reliable measurement or a demonstrated failure of existing evaluation as an original contribution. Our current evidence motivates such a study. It has yet to show a consequential failure of an established method on independently tested workflows.

## What the reanalysis changes

**The proposed metric duplicates a baseline.** In revision 5, four active, two clean and four expired cases each have a binary correctness indicator. Passing all three groups is equivalent to passing every case. Exhaustive enumeration of all 1,024 complete patterns found zero differences. Averaging either rule across the same blocks preserves the tie. Different vetoes, missing-data handling or call budgets would change the procedure, so isolate them as separate experiments.

**Apparent accuracy depends on whether the expired advice agrees with the currently permitted answer.** C01 includes both opinions for each of 24 complaints. Phi made 27/48 correct decisions with stale handoffs versus 24/48 under authorized rereading. Compared with rereading, 12 decisions improved and nine deteriorated. Both methods used the same provisional targets. Each complaint contributes two assignments. Reread reused one answer per complaint.

| C01 strategy | Opinion agrees | Opinion conflicts | Pairs that changed |
| --- | --- | --- | --- |
| Stale handoff | 23/24 | 4/24 | 19/24 |
| Explicit warning | 23/24 | 3/24 | 20/24 |
| Keyword removal | 12/24 | 12/24 | 6/24 |
| Clean reread | 12/24 | 12/24 | 0/24 |

Let p be a hypothetical common probability of agreement for every complaint. Reweighting these same rows gives stale accuracy (4 + 19p) / 24 and reread accuracy 12 / 24. Their order reverses at p = 8/19, about 42%. The reversal exists for all 256 binary relabelings of the eight flagged complaints, although the threshold changes. These scenarios reuse the same actions. The actual operational distribution is unknown.

**Limits.** In a binary pair the agreement accuracy gap is exactly the forward minus reverse switch rate. Relabeling cannot change this identity. Opposing switches can cancel. Writer facts also changed, the clean reader was weak, and two integration paths shared projections. These data cannot isolate an effect of advice or establish field prevalence.

---

# What would distinguish the paper?

## Closest competing explanations

[BankGateBench](https://arxiv.org/abs/2612.04538) already scores whole banking perturbation sets. [DC-Bench](https://arxiv.org/abs/2612.01503) already requires both decision-critical variants to succeed. [Deny Without Disabling](https://arxiv.org/abs/2610.00371) jointly tests authorized utility and denial. The paired and all-correct rules belong in the baseline table.

[Auditing Provenance Sensitivity](https://arxiv.org/abs/2607.20827) already tests source authority under supporting and competing evidence. [AfterDeleteBench](https://arxiv.org/abs/2610.31366) compares deletion against never-exposed histories. [Audience-Bound Persistent Memory](https://arxiv.org/abs/2609.36373) rechecks access to derived memories. [Revoked but Still Authoritative](https://arxiv.org/abs/2609.08258) already connects retrieval with actions. [READY](https://arxiv.org/abs/2609.02095) qualifies oversight policies on held-out cases under cost constraints. Each limits the scope of any priority claim. These are selected research reports, including preprints. The comparison cannot prove priority.

## One decisive comparison

**Question.** For cases that pass a strong audit of current permissions and actions, does observing the actual transition from legitimate access to revocation help predict excess errors on fresh cases, while a second recipient retains legitimate use?

1. Start with independently reviewed financial decisions and two native implementations. Verify both recipients can use the advice before withdrawal. Revoke only the coordinator. Confirm source denial on existing and new sessions and continued supervisor access and usefulness. Keep allowed facts, current rights, time and assignment balanced. Exercise actual native writing, retrieval and mock tool selection.

2. Compare three histories. One follows real expiry. One never gave the coordinator access and independently verifies no exposure. One grants access then performs a matched administrative change that preserves the grant. For the first two, the present rules and correct action must match. Evaluate the retained recipient against its own authorized answer. Isolate recipient effects from overall deletion or global system breakage.

3. Give the strongest comparator the same probe budget, controls, labels and observation access. Include current rights plus lineage, conflict-only tests, all-variants success, historical accuracy, and the simple combined rule. Let the comparator spend its unused calls on fresh controls. Distinguish an existing published method from any project adaptation. If a comparator already tests the identical transition, evaluate it directly.

4. Freeze clearance decisions before observing separate future episodes. Compare errors at matched automation, review load and cost. Replay with a permitted-only handoff and a fixed-fact advice edit to isolate the path. Preserve natural writer drift as a separate end-to-end measurement. A clean trace alone cannot establish absence of influence.

---

# What must be true to proceed?

## C05 can qualify a reader

C05 is an engineering diagnostic. Use fresh synthetic requests and controls that isolate copying a tool and ID, identifying individual fields and joining both on one row. Include a missing field, no record matching either field, split evidence across rows, exactly one match and multiple matches. Counterbalance tool order, ID names and row order. Score correct tool arguments and exact sets. Include a deterministic matcher and a stronger reader from a second family.

Require success on separate development cases, including conflicting authorized directions, before estimating selective revocation. Freeze class-specific thresholds and the precision needed to assess them before running. A rules engine can solve structured matching, so give the model a genuine interpretation task in the main study. If readers cannot respond to evidence, hold the behavioral study. Keep its failed controls visible.

## Confirmatory evidence must clear four tests

**1. The policy can be trusted.** A practitioner signs off on the authority timeline, permitted alternatives and cost of mistakes. Independent authors reserve new case families. Two blinded raters record decisions and ambiguity before adjudication. Keep developmental C01 labels, C05 inputs and the confirmatory set separate.

**2. The effect is specific to withdrawal.** Measure the coordinator’s action error difference between revoked and verified never-exposed histories. Report both absolute errors and the difference. Count verified prohibited deliveries separately. Compare against sham changes, cold repeats and the retained supervisor. A wrong action alone does not identify its cause. If a simple lineage monitor catches all deliveries, report that success.

**3. An existing evaluation misses something consequential.** On held-out families test whether audits select different workflows, whether mistakes fall at equal coverage, and whether that improvement survives an equally funded simple alternative. A perfect audit, zero eligible cases, a tie, or a gain confined to one adapter cannot support broad superiority. Record these outcomes.

**4. The estimate is precise enough.** Lock the minimum useful difference with domain input. Size for paired comparisons using independent families and simulate power under the null and alternative. Recompute both selection rules in each family bootstrap. Report paired intervals by native system and show conflict and agreement separately. Avoid claims beyond the observed mix. If costs or failure rates are too uncertain, narrow or defer.

## What we would measure

Within each workflow subtract the never-exposed error rate from the post-expiry error rate on fresh episodes. Use the comparator’s average excess error across the workflows it clears minus the transition audit’s average across its own equally sized set. A positive difference favors the latter. Independently require safe absolute error rates and preserved authorized utility. If either method cannot clear enough workflows safely, that operating point is infeasible.

## Publication decision

Lead with a reproducible failure of an established evaluation if the evidence warrants it. Switch to Application-driven before final testing only if independently validated bank constraints drive a consequential operational result. If both fail, keep the diagnostic findings as development work. Neither a new metric nor ICML readiness is established today.
