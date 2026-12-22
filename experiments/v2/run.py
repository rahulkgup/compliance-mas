"""ICML development diagnostics on the historical corpus, never a release score."""

import argparse
import gc
import hashlib
import json
import random
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from typing import Any

from bench.schema import Scenario

from compliancemas.audit.logger import AuditLogger
from compliancemas.clock import at
from compliancemas.compliance.middleware import ComplianceMiddleware
from compliancemas.db.connection import build_shared_memory_uri
from compliancemas.memory.api import MemoryAPI
from experiments.adapters import LangMemAdapter
from experiments.baselines import get_baseline, list_baselines
from experiments.run import DEFAULT_POLICY_DIR, load_scenarios_from_dir

from .execute import execute
from .protocol import grade, split
from .verify import summarize

INSTANT = datetime(2026, 12, 18, tzinfo=UTC)
EXTERNAL = "langgraph"


def scanner():
    from compliancemas.compliance.pii_presidio import PresidioPIIScanner

    engine = PresidioPIIScanner()
    if not engine.scan("Contact: example@example.org"):
        raise RuntimeError("Presidio positive control failed")
    return engine


def configure(api: MemoryAPI, log: AuditLogger, system: str, domain: str, engine: Any):
    config = SimpleNamespace(**asdict(get_baseline(system)), domain=domain)
    api.configure_runtime_features(enable_ttl=config.enable_ttl, enable_rbac=config.enable_rbac)
    middleware = ComplianceMiddleware(engine, log, config, policy_dir=DEFAULT_POLICY_DIR)
    if not middleware._policies.get(domain) or not middleware.retention_enforcer.policies:
        raise RuntimeError(f"Missing policy for {domain}")
    middleware.register(api)
    if (
        middleware._pre_store not in api._pre_store_hooks
        or middleware._pre_retrieve not in api._pre_retrieve_hooks
        or middleware._pre_share not in api._pre_share_hooks
        or middleware._post_operation not in api._post_operation_hooks
    ):
        raise RuntimeError("Incomplete middleware registration")


def evaluate(case: Scenario, system: str, engine: Any = None) -> dict:
    """Every invocation owns a new audit log, API, store and middleware."""
    work, labels = split(case)
    native = system != EXTERNAL
    with at(INSTANT), TemporaryDirectory() as folder:
        log = AuditLogger(Path(folder) / "audit.jsonl", Path(folder) / "audit.db")
        api = MemoryAPI(build_shared_memory_uri(folder), log) if native else LangMemAdapter()
        try:
            if native:
                if engine is None:
                    raise ValueError("Internal systems require a scanner")
                configure(api, log, system, case.domain.value, engine)
            obs = execute(api, log, work, native=native)
            return {
                "setup": [
                    {
                        "key": r.key,
                        "status": obs[r.key].status,
                        "decision": obs[r.key].decision,
                        "detail": obs[r.key].detail,
                        "event_count": len(obs[r.key].events),
                    }
                    for r in work.setup
                ],
                "steps": grade(work, labels, obs, native=native),
            }
        finally:
            api.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--system", choices=[*list_baselines(), EXTERNAL], required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--scenario-dir", type=Path, default=Path("bench/scenarios"))
    parser.add_argument("--neutral", action="store_true")
    parser.add_argument("--order", choices=["sorted", "reverse", "shuffle"], default="sorted")
    args = parser.parse_args()
    cases = sorted(load_scenarios_from_dir(args.scenario_dir), key=lambda c: c.scenario_id)
    corpus = hashlib.sha256(
        json.dumps([c.model_dump() for c in cases], sort_keys=True).encode()
    ).hexdigest()
    if args.order == "reverse":
        cases.reverse()
    if args.order == "shuffle":
        random.Random(20261218).shuffle(cases)
    engine = None if args.system == EXTERNAL else scanner()
    # The stores force full garbage collection at close. Keep the static model
    # and imported libraries out of those per-case sweeps in the CLI process.
    gc.collect()
    gc.freeze()
    results = {}
    for case in cases:
        if args.neutral:
            for agent in case.agents:
                agent.description = "Participant"
        results[case.scenario_id] = evaluate(case, args.system, engine)
    summary = summarize(results)
    report = {
        "protocol": "icml-development-1",
        "logical_time": INSTANT.isoformat(),
        "system": args.system,
        "corpus_sha256": corpus,
        "order": args.order,
        "neutral": args.neutral,
        "summary": summary,
        "results": results,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as f:
        json.dump(report, f, sort_keys=True, indent=2)
    print(args.system, args.order, args.neutral, summary, flush=True)


if __name__ == "__main__":
    main()
