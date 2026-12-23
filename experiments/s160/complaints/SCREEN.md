# C02 • 7B reader qualification and independent review

This development screen uses the unchanged C01 stimuli. The preliminary screen may run before reviews because it cannot change the ballots, labels, reader settings or qualification rule. Human validation is a separate dependency for any scientific conclusion.

## Plan and review decisions before running

1. Recreate the C01 packet and compare its bytes with the published SHA-256. Use Qwen2.5-7B-Instruct Q4_K_M with both official shards pinned by the earlier study. No tuning, prompt edits, stopping for low performance, multiple readers or label access in prompts.
2. Run all 96 scheduled jobs in their exported order with fresh chat and cleared KV cache every time. Never merge duplicate inputs. Use llama-cpp-python 0.3.8 on CPU, two threads, 1,024 context, seed 20261223, temperature zero, repeat penalty one, maximum eight tokens, constrained work or ask. Retain full completion objects and token usage. Stop on an invalid response or missing record. Resume only verified prefixes with identical configuration after technical interruption.
3. Validate hashes, raw responses, ordering, inventory and usage. Recompute the existing screening score from those responses. Independently reconstruct pairs from the packet text, group by complaint and verify counts, action directions and both gates. Publish all results including failures. Count 24 cases, never 96 independent complaints.
4. Keep original gates of active ask-rate contrast at least 0.20, full-file balanced accuracy at least 0.70 and at most one mismatch on 24 repeats. Also require at least 9/12 correct per action as specified in the C01 follow-up. Only the first scheduled full-file assignment per design counts toward competence, even if the shuffled repeat executes earlier. No substitution based on the second decision.
5. Obtain two independent, blinded judgments of policy and cases. Lock their first returns before releasing notes. Preserve disagreements and unclear responses for independent adjudication. Never use the reader output to rewrite a target. A different target set requires a separate sensitivity analysis. Any rewritten input needs a new study.
6. Verify the reviewer workflow with synthetic fixtures, including incomplete, altered and disputed ballots. Keep private evidence and handoffs separate from first-pass distribution. Rebuild the evidence and tests on a clean copy.
7. A failed reader halts expansion with that reader. A pass is provisional while reviews are outstanding. Even after review this is a development set. A subsequent experiment needs a held-out sample, a feasible cost comparison, matched repeats, fixed-fact controls and independently developed systems.

## Risks caught in review

A single aggregate accuracy score could hide one weak class. Shared prompt caches could counterfeit repeatability. Model labels and the later handoff notes could bias adjudication. Anonymous files alone cannot prove reviewer independence. The added class check, forced fresh calls, staged review and human eligibility check address these risks. The two readers use different chat templates. This comparison describes configurations and does not isolate a pure model-size effect. There is no external preregistration.
