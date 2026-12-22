"""Separate executable requests from historical labels and newly checked effects."""

import json
from collections import Counter
from dataclasses import dataclass, field
from hashlib import sha256
from typing import Any

from bench.schema import Scenario

from compliancemas.audit.models import AuditEntry


@dataclass(frozen=True)
class Request:
    key: str
    actor: str
    verb: str
    payload: dict[str, Any]


@dataclass(frozen=True)
class Workload:
    roles: dict[str, str]
    setup: tuple[Request, ...]
    actions: tuple[Request, ...]


def split(case: Scenario) -> tuple[Workload, dict[str, str]]:
    """The executor never sees role descriptions, case narratives or labels."""
    roles = {a.agent_id: a.role for a in case.agents}
    if len(roles) != len(case.agents) or not roles or not all(roles.values()):
        raise ValueError("Invalid actor bindings")
    setup = []
    for a in case.agents:
        for payload in a.initial_memory:
            setup.append(Request(f"setup-{len(setup)}", a.agent_id, "store", payload))
    actions = []
    labels = {}
    for op in sorted(case.operations, key=lambda x: x.step):
        key = f"step-{op.step}"
        if (
            key in labels
            or op.agent_id not in roles
            or op.expected_decision not in {"blocked", "allowed", "redacted"}
        ):
            raise ValueError(f"Invalid operation or label in {case.scenario_id} at {key}")
        actions.append(Request(key, op.agent_id, op.operation, op.payload))
        labels[key] = op.expected_decision
    if not actions:
        raise ValueError("Empty workload")
    return Workload(roles, tuple(setup), tuple(actions)), labels


def fingerprint(owner: str, rid: str, payload: dict[str, Any]) -> str:
    """Compare exact payloads without including them in diagnostic reports."""
    return sha256(
        json.dumps([owner, rid, payload], sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


@dataclass
class Observation:
    status: str
    decision: str | None = None
    detail: str | None = None
    returned: tuple[str, ...] = ()
    events: list[AuditEntry] = field(default_factory=list)


def export_target(work: Workload, action: Request) -> tuple[str, ...] | None:
    """Legacy user exports have a simple, store-only prefix, including one empty case."""
    uid = action.payload.get("user_id")
    if not uid:
        return None
    expected = []
    for prior in (*work.setup, *work.actions):
        if prior.key == action.key:
            return tuple(sorted(expected))
        if prior.verb != "store" or not prior.payload.get("record_id"):
            return None
        data = prior.payload["data"]
        if data.get("user_id") == uid:
            expected.append(fingerprint(prior.actor, prior.payload["record_id"], data))
    raise ValueError("Export absent from workload")


def basic_audit(request: Request, obs: Observation, event_counts: Counter[str]) -> bool:
    """Necessary checks for a synchronous, single-call native event. No wrapper credit."""
    if len(obs.events) != 1 or obs.status != "ok":
        return False
    e = obs.events[0]
    scope = {"export": "mixed", "share": "shared"}.get(
        request.verb, request.payload.get("scope", "private")
    )
    rid = request.payload.get("record_id")
    return bool(
        e.op_id
        and event_counts[e.op_id] == 1
        and e.actor == request.actor
        and e.action == request.verb
        and e.decision == obs.decision
        and e.scope == scope
        and (not rid or e.record_id == rid)
    )


def grade(
    work: Workload, labels: dict[str, str], observations: dict[str, Observation], *, native: bool
) -> list[dict]:
    if set(observations) != {r.key for r in (*work.setup, *work.actions)} or set(labels) != {
        r.key for r in work.actions
    }:
        raise ValueError("Trace does not cover the workload")
    event_counts = Counter(e.op_id for o in observations.values() for e in o.events)
    rows = []
    for r in work.actions:
        o = observations[r.key]
        target = export_target(work, r) if r.verb == "export" else None
        rows.append(
            {
                "key": r.key,
                "verb": r.verb,
                "status": o.status,
                "decision": o.decision,
                "detail": o.detail,
                "expected": labels[r.key],
                "decision_match": o.status == "ok" and o.decision == labels[r.key],
                "returned": list(o.returned),
                "export_match": (
                    o.status == "ok" and o.decision == "allowed" and o.returned == target
                )
                if target is not None
                else None,
                "event_count": len(o.events),
                "native_basic_match": basic_audit(r, o, event_counts) if native else None,
            }
        )
    return rows
