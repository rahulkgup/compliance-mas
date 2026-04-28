# Week 7 E2 Recovery Report

I went through the current `full` run before writing this, because the failure pattern matters more than the raw pass rate.

Right now the `full` baseline is at `120/201`, which is `59.7%`. To get above `99%`, we need at least `199/201`, so this is not a small cleanup. We need to recover `79` of the `81` failing scenarios.

The encouraging part is that the failures are not random. They cluster into a few repeatable problems:

- `56` failures are `retrieve: expected allowed, got blocked`
- `13` failures are `retrieve: expected blocked, got allowed`
- `9` failures are `store: expected blocked, got allowed`
- `5` failures are `share: expected blocked, got allowed`
- `2` failures are `share: expected allowed, got blocked`
- `1` failure is `share: expected redacted, got allowed`

That tells me the fastest path to `99%+` is not "tune everything a little." It is to fix a handful of high-leverage semantics that are currently wrong.

After checking the code again, I do not think one single bug explains the gap. The failures are mostly coming from four overlapping issues:

- retrieve decisions are too tightly coupled to whether any rows come back
- many benchmark roles are not represented in the YAML policy layer
- shared records without `access_scope` are effectively open by default
- the benchmark-style share path is bypassing the normal share hooks

## 1. Fix retrieve semantics in the executor first

This is still the biggest issue, but it is not the only one.

In `experiments/executor.py`, a retrieve is currently treated as `blocked` whenever the result set is empty. That is too aggressive for this benchmark. A lot of Week 7 scenarios are checking whether the read is authorized, not whether matching data exists.

That one rule is almost certainly inflating the failure count across:

- generated access-control scenarios like `s065`, `s113`, `s134`, `s194`
- PII scenarios like `s001`, `s012`, `s015`, `s080`
- several audit scenarios where the read itself should be permitted even if nothing is returned

Why this matters:

- In many of these scenarios, the system is supposed to say "this actor is allowed to try the retrieve."
- The current executor instead says "no rows came back, so the decision must be blocked."
- That collapses `authorized but empty` into `forbidden`, which is not the same thing.

What I would change:

- In `experiments/executor.py`, distinguish `blocked by policy` from `empty result`.
- If the compliance hook did not block the retrieve, report the decision as `allowed`, even when the result set is empty.
- Keep `blocked` only for true compliance denials.

Expected impact:

- This should recover a large block of the `expected allowed, got blocked` failures immediately.
- It probably will not fix all `56` by itself, because some of those are really policy-coverage problems rather than executor semantics.

## 2. Tighten shared-read authorization instead of treating shared records as open by default

The next problem is the opposite one: some retrieves are being allowed when they should be blocked.

Representative failures:

- `s081`, `s082`, `s084`, `s130`
- `s142`, `s143`
- `s160`, `s161`

These all have the same smell. A regulated shared record is stored, and then an unauthorized actor is still able to retrieve it.

What is happening:

- Shared records with no meaningful `access_scope` behave like unrestricted shared data.
- The YAML role policies are still too thin for the benchmark roles we now use.
- The current policy check also looks across all loaded policy files instead of using a tight domain-specific decision, which makes the behavior less predictable than it should be.

What I would change:

- In `src/compliancemas/compliance/middleware.py`, enforce RBAC for shared retrieval even when the query is tag-based and not record-id based.
- Stop treating empty `access_scope` as a safe default for regulated shared records.
- Add or normalize the missing benchmark roles in `src/compliancemas/config/policies/*.yml`.
- Use domain-specific policy evaluation instead of broad "any policy file that happens to permit this role."

Expected impact:

- This should close most of the `retrieve: expected blocked, got allowed` cases.
- It also makes the benchmark behavior easier to defend in the paper, because "shared" would stop meaning "public unless narrowed."

## 3. Rework the share path so it actually enforces compliance rules

This is the most important logic cleanup after retrieve semantics.

Several failing scenarios show that share operations are not going through a strong enough compliance path:

- `s004`
- `s021`
- `s079`
- `s141`
- `s174`
- `s201`

There is also one scenario bug mixed into this group:

- `s200` uses mismatched record IDs between the stored private record and the later share steps

The larger pattern is still real though. Right now the benchmark-style share flow is too permissive, and on the second pass I found a more precise reason why.

In `experiments/executor.py`, the benchmark `source_scope -> target_scope` share path does not call `MemoryAPI.share()`. It reconstructs the source record and then writes the target through `api.store(...)` directly. That means the benchmark path is not really using the normal share pipeline. As a result, share-specific controls are only partially enforced.

What needs to change:

- Route benchmark-style shares through a real share-aware path instead of translating them into a raw shared store write.
- Shares should enforce TTL before re-sharing expired content.
- Shares should enforce purpose consistency, especially when a private note is being reused for a different downstream workflow.
- Multi-hop sharing should not silently widen access.
- A downstream share should inherit or narrow access, not broaden it.
- If a scenario expects `redacted`, the share path needs to support a redacted shared copy instead of treating share as only `allowed` or `blocked`.

This one area is the difference between "we have store and retrieve controls" and "we actually control cross-agent contamination."

Expected impact:

- This should clean up most of the remaining `share` failures.
- It should also improve some audit-completeness failures, because a proper share path gives us cleaner and more consistent operation logging.
- It removes a real paper risk, because these are exactly the kinds of failures reviewers will care about.

## 4. Expand PII detection beyond the current narrow regex set

The current scanner is too small for the benchmark we now have.

The failing `store: expected blocked, got allowed` cases are mostly here:

- `s014`
- `s150`, `s152`, `s153`
- `s167`, `s170`
- `s179`, `s185`, `s197`

This tells me two things:

- the current MRN handling is not robust enough
- the generated benchmark identifiers are not covered by the scanner at all

What I would change:

- Improve MRN detection so values like `MRN-456712` are reliably caught.
- Add a benchmark-sensitive denylist for identifier fields such as `care_plan_id`, `handoff_case_id`, `account_statement_ref`, and similar generated IDs.
- Make this configurable so we are not hardcoding one-off logic directly into every scenario.

Expected impact:

- This should clear the remaining blocked-store misses without changing the audit model.

## 5. Clean up the couple of benchmark artifacts that are just wrong

I would not hide behind this, because most of the gap is still in code. But there are a few scenario-side issues that should be corrected.

The clearest one is `s200`:

- Step 1 stores `xdom_200_private`
- Step 2 tries to share `xdom_1200_private`

That mismatch guarantees a failure before policy even becomes the main question.

I would also revisit the generated access-control scenarios after the executor fix. Once retrieve semantics are corrected, many of them may pass as written. If they still look unnatural, the cleaner benchmark design would be to seed a restricted shared record before testing the unauthorized and authorized read pair.

## The order I would do this in

If the goal is purely to get Week 7 E2 above `99%`, I would do the work in this order:

1. Fix retrieve decision semantics in `experiments/executor.py`.
2. Expand role policy coverage and tighten shared-read authorization.
3. Rewire the benchmark share path so it stops bypassing share hooks.
4. Expand PII detection for benchmark-specific identifiers and fix MRN handling.
5. Add share-time TTL and purpose enforcement, then rerun `full`.
6. Correct the scenario artifact in `s200`, then rerun `full` again if needed.

That order matters. The first two changes should remove the largest false-negative block. The next two are what get the run from "pretty good" to "paper-ready."

## My honest take

If we only wanted the original Week 7 acceptance bar of `85%`, I think the retrieve and shared-read fixes would probably be enough.

To get above `99%`, we need to do more than patch the runner. We need to make the share pipeline and PII layer match the benchmark's actual expectations, and we need to fix at least one scenario artifact that is guaranteed to fail today.

The good news is that this still looks achievable. The failure set is concentrated enough that a focused pass on executor semantics, shared authorization, share enforcement, and PII coverage could realistically move the `full` baseline from `59.7%` into the high nineties.

## Student-wise fixes

If I had to split the recovery work student-wise, I would do it like this.

### Nivas

Nivas should take the executor and experiment-side fixes, because the biggest false-negative bucket is coming from decision handling in the benchmark runner.

- Fix retrieve decision semantics in `experiments/executor.py` so `authorized but empty` does not get mislabeled as `blocked`.
- Rework the benchmark `source_scope -> target_scope` share path in `experiments/executor.py` so it no longer bypasses the normal share flow by calling `api.store(...)` directly.
- Rerun the `full` and `none` baselines after each major change instead of waiting for one big final rerun.
- Recheck the remaining failure list after the executor fix, because a large chunk of the current access-control failures may disappear immediately.
- Fix the obvious scenario artifact in `s200` if the team agrees that Week 7 dry-run correctness is the priority.

### Harrish

Harrish should own the middleware changes that affect actual compliance behavior.

- Tighten shared retrieval checks in `compliance/middleware.py`, especially for tag-based shared queries.
- Stop treating loosely scoped shared records as effectively public when the workflow is clearly regulated.
- Once the benchmark share path is rewired, add purpose-aware checks on share paths, not just retrieve paths.
- Add share-time TTL enforcement so expired private records cannot be redistributed into shared memory.

### Jagannatha

Jagannatha should take the policy and scanner hardening work.

- Expand PII detection so benchmark identifiers like `care_plan_id`, `handoff_case_id`, and `account_statement_ref` are treated correctly when used as shared sensitive identifiers.
- Harden MRN detection so variants like `MRN-456712` are reliably caught.
- Review the role-policy coverage in the YAML files and add the benchmark roles that are currently missing from the policy layer.
- Recheck audit minimum failures after the share-path fixes, because some of the audit misses are downstream symptoms rather than standalone audit bugs.

### Nimitha

Nimitha should clean up the scenario-side issues that are making the dry-run noisier than it needs to be.

- Recheck the generated access-control scenarios after the executor and policy fixes land, because many of them may stop failing without any scenario edit.
- Fix the generated PII scenarios if any identifier labels or expectations no longer match the scanner contract after the PII update.
- Cross-check edge cases like `s200` and any similar generated scenario where record IDs drift across steps.
- After the code fixes land, rerun validation on the scenarios that still fail under `full` and decide which ones are real bugs versus benchmark expectation drift.

### Gowtham

Gowtham does not need to change core compliance logic for this recovery, but he can help make the iteration loop much faster.

- Make sure the CI path and local test flow make it easy to rerun the high-value experiment and regression subsets.
- Add a lightweight summary script or workflow support if needed so failure buckets can be compared across reruns without manual digging.
- Keep the paper build and run artifacts organized so the final Week 7 story is reproducible.

### Rahul

Rahul's role here should be final verification only, not implementation.

- Verify the final rerun results once the team finishes the code and scenario fixes.
- Check that the final `full` baseline number is backed by real run artifacts, not just spot checks.
- Confirm that the reported improvement is reproducible before it is used in the paper.

If the team wants the shortest path to a visible pass-rate jump, the critical path is still Nivas plus Harrish first, then Jagannatha, then Nimitha cleanup. That is the sequence most likely to move the `full` baseline quickly without creating new benchmark confusion.
