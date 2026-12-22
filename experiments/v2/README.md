# ICML development diagnostics

Use this opt-in runner for the historical 274-case suite. The original CLI is retained for legacy replication. The development protocol exposes gaps in observability and does not produce a scenario conformance percentage.

## Reproduce locally

From the project root, use the locked environment with Python 3.12, Presidio and en_core_web_sm. Use a fresh output directory. The internal CLI checks scanner initialization and a positive example, domain policies and middleware registration. The external system runs the local LangGraph InMemoryStore through the project's custom adapter, with no wrapper event credit.

```bash
uv sync --frozen --group dev
source .venv/bin/activate
export PYTHONPATH=src:.
export LITELLM_LOCAL_MODEL_COST_MAP=True
pytest -o addopts='' -q tests/test_experiments/test_icml.py
out=runs/icml-development
for system in full none langgraph; do
    python -m experiments.v2.run --system "$system" --out "$out/$system-base.json"
    python -m experiments.v2.run --system "$system" --neutral --out "$out/$system-neutral.json"
    python -m experiments.v2.run --system "$system" --order reverse --out "$out/$system-reverse.json"
    python -m experiments.v2.run --system "$system" --order shuffle --out "$out/$system-shuffle.json"
done
python -m experiments.v2.access_control --out "$out/controls.json"
python experiments/v2/verify.py "$out"
```

The standalone verifier recalculates every reported total from the normalized rows.
It also checks each decision match, unique operation keys within cases, and consistent
control markers across the three systems. It cannot recover raw events from normalized
data or independently establish the correctness of the original policy labels.

## What to interpret

- Each run uses a fresh API, database and log per case. The logical clock is fixed at 2026-12-18 00:00 UTC. The reference store considers records expired strictly after the deadline. Domain is the case domain. Harness roles come from actor bindings. The legacy data provide no authenticated tenant service.
- Requests omit labels and narratives. An explicit policy hook denial is distinct from a missing row, a plain permission error or a failed action. Returned records are compared using SHA-256 over owner, ID and canonical payload. These hashes are internal diagnostics, not a privacy guarantee.
- A nonempty read establishes delivery. It says nothing about whether each field was permitted. An empty result without an explicit denial is unobservable for decision grading. Measure actual exposure independently with the grant control. Two role assignments for each of 41 legacy cases repeat one template. Treat this as an engineering check. Never count these probes as an independently authored holdout.
- The user export check compares exact returned records against the legacy store-only prefix. It allows an empty export only when no fixture belongs to that user. Scope transfers lack a public equivalent. Relative TTL conventions are unresolved. A forget call alone cannot establish erasure. Unsupported cases, failed setup and ambiguous responses stay visible.
- The basic event check considers a synchronous single-event window, excludes setup, checks event ID uniqueness, actor, verb, scope, decision and supplied record ID, and verifies the per-case hash chain. Multi-owner shared queries can create multiple native events. A complete audit metric requires correlation per subcall, evidence rules for cascades, policy version, and reason validation. Raw temporary audit files are discarded. The normalized report supports comparisons, not a forensic archive.
- Historical expectations are diagnostics only. Later operations may depend on unsupported earlier calls. Validate all dependencies, state changes, redactions and delivered content with independent labels before estimating performance. The production middleware's domain and retention rules require separate review. No publication ranking should use these reports.
