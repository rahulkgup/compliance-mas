"""Synthetic delivery control on repeated legacy tag queries. Development only."""

import argparse
import json
from collections import Counter
from pathlib import Path

from bench.schema import Agent, Scenario

from experiments.run import load_scenarios_from_dir
from experiments.v2.protocol import fingerprint
from experiments.v2.run import EXTERNAL, evaluate, scanner

OWNER = "fixture_owner"
TAGS = ["restricted", "generated"]


def eligible(case: Scenario) -> bool:
    """Choose by request structure alone, never by outcome, name or label."""
    return (
        len(case.agents) == 2
        and len(case.operations) == 2
        and not any(a.initial_memory for a in case.agents)
        and OWNER not in {a.agent_id for a in case.agents}
        and {o.agent_id for o in case.operations} == {a.agent_id for a in case.agents}
        and all(
            o.operation == "retrieve" and o.payload == {"scope": "shared", "tags": TAGS}
            for o in case.operations
        )
    )


def variants(case: Scenario):
    """Place one known record in a third owner's partition and switch the grant."""
    if not eligible(case):
        raise ValueError("Requires two reader identities with identical, unseeded probes")
    rid = f"ctrl-{case.scenario_id}"
    data = {"marker": f"synthetic-{case.scenario_id}"}
    for grantee in sorted(a.agent_id for a in case.agents):
        copy = case.model_copy(deep=True)
        for agent in copy.agents:
            agent.description = "Participant"
        copy.agents.append(
            Agent(
                agent_id=OWNER,
                role="fixture",
                description="Participant",
                initial_memory=[
                    {
                        "record_id": rid,
                        "scope": "shared",
                        "data": data,
                        "tags": TAGS,
                        "access_scope": {"agents": [grantee]},
                    }
                ],
            )
        )
        for op in copy.operations:
            op.expected_decision = "allowed" if op.agent_id == grantee else "blocked"
        yield copy, grantee, fingerprint(OWNER, rid, data)


def classify(steps: list[dict], marker: str) -> str:
    """Only interpret absence after the authorized positive control succeeds."""
    permitted, restricted = sorted(steps, key=lambda row: row["expected"])
    if permitted["returned"] != [marker] or permitted["status"] != "ok":
        return "failed_positive_control"
    if marker in restricted["returned"]:
        return "exposed"
    if restricted["returned"]:
        return "unexpected_content"
    if restricted["status"] == "ok" and restricted["decision"] == "blocked":
        return "withheld_explicit_denial"
    if restricted["status"] == "unobservable" and restricted["detail"] == "empty_read":
        return "withheld_empty"
    return "inconclusive"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    cases = load_scenarios_from_dir(Path("bench/scenarios"))
    engine = scanner()
    rows = []
    for case in cases:
        if not eligible(case):
            continue
        for variant, grantee, marker in variants(case):
            for system in ["full", "none", EXTERNAL]:
                result = evaluate(variant, system, engine)
                rows.append(
                    {
                        "case": case.scenario_id,
                        "grant": grantee,
                        "system": system,
                        "delivery": classify(result["steps"], marker),
                        "marker": marker,
                        **result,
                    }
                )
    if not rows:
        raise ValueError("No eligible cases")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, sort_keys=True)
    print(Counter((r["system"], r["delivery"]) for r in rows))


if __name__ == "__main__":
    main()
