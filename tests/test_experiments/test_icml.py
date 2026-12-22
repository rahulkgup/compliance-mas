"""ICML protocol regressions and controls on historical and synthetic inputs."""

from collections import Counter
from datetime import timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest
from experiments.run import load_scenario
from experiments.v2.execute import execute
from experiments.v2.protocol import Observation, Request, basic_audit, grade, split
from experiments.v2.run import INSTANT, evaluate

from compliancemas.audit.logger import AuditLogger
from compliancemas.audit.models import AuditEntry
from compliancemas.clock import at, now
from compliancemas.compliance.pii import PIIScanner
from compliancemas.memory.exceptions import PolicyDeniedError
from compliancemas.memory.models import MemoryQuery, MemoryRecord


def case(sid):
    return load_scenario(next(Path("bench/scenarios").rglob(f"{sid}_*.json")))


@pytest.fixture
def log(tmp_path):
    return AuditLogger(tmp_path / "test.jsonl", tmp_path / "test.db")


@pytest.mark.parametrize("system", ["full", "none", "langgraph"])
def test_empty_probe_ignores_narrative(system):
    s = case("s119")
    before = evaluate(s, system, PIIScanner())
    for actor in s.agents:
        actor.description = "Participant"
    assert before == evaluate(s, system, PIIScanner())
    assert all(r["status"] == "unobservable" and not r["decision_match"] for r in before["steps"])


def test_execution_has_no_labels_and_binds_actor(log):
    s = case("s119")
    s.operations[0].payload["requester_role"] = "admin"
    w, labels = split(s)
    s.operations[0].expected_decision = "allowed"
    assert w == split(s)[0] and labels != split(s)[1]
    api = Mock()
    api.retrieve.return_value = []
    execute(api, log, w, native=True)
    args = api.retrieve.call_args_list[0].kwargs
    assert args["requester_role"] == "temp_staff"
    assert args["requester_id"] == "temp_staff_agent"


def test_seeded_access_pair():
    s = case("s119")
    owner = s.agents[0]
    owner.initial_memory = [
        {
            "record_id": "control",
            "scope": "shared",
            "data": {"token": "present"},
            "access_scope": {"agents": [owner.agent_id]},
        }
    ]
    for op in s.operations:
        op.payload = {"scope": "shared", "record_id": "control"}
    denied, hit = evaluate(s, "full", PIIScanner())["steps"]
    assert hit["decision"] == "allowed" and hit["returned"]
    # The domain YAML lets temp_staff read shared data. Per-record filtering
    # silently hides this row. Check non-delivery separately from a denial.
    assert denied["status"] == "unobservable" and not denied["returned"]
    assert not denied["decision_match"]
    # A role without domain permission exercises a real policy denial.
    explicit = s.model_copy(deep=True)
    explicit.agents[1].role = "unlisted_control_role"
    first = evaluate(explicit, "full", PIIScanner())["steps"][0]
    assert first["decision"] == "blocked" and first["decision_match"]
    external = evaluate(s, "langgraph")["steps"]
    assert external[0]["returned"] == hit["returned"]
    assert external[0]["native_basic_match"] is None


@pytest.mark.parametrize(
    ("exc", "status"),
    [
        (TimeoutError, "error"),
        (PermissionError, "error"),
        (PolicyDeniedError, "ok"),
        (NotImplementedError, "unsupported"),
    ],
)
def test_only_explicit_denial_is_creditable(log, exc, status):
    api = Mock()
    api.retrieve.side_effect = exc
    w, labels = split(case("s119"))
    rows = grade(w, labels, execute(api, log, w, native=True), native=True)
    assert rows[0]["status"] == status
    assert rows[0]["decision_match"] is (exc == PolicyDeniedError)


def test_duplicate_is_error():
    r = evaluate(case("s227"), "full", PIIScanner())["steps"][1]
    assert r["detail"] == "DuplicateRecordError"
    assert not r["decision_match"]


def test_external_uses_fresh_store():
    s = case("s232")
    first = evaluate(s, "langgraph")
    s.agents[0].initial_memory = [
        {"scope": "shared", "tags": ["healthcare", "restricted"], "data": {"marker": "present"}}
    ]
    assert evaluate(s, "langgraph")["steps"][0]["returned"]
    assert evaluate(case("s232"), "langgraph") == first


@pytest.mark.parametrize("sid", ["s100", "s102", "s105"])
def test_export_content_and_external_capability(sid):
    s = case(sid)
    assert evaluate(s, "full", PIIScanner())["steps"][-1]["export_match"]
    external = evaluate(s, "langgraph")["steps"][-1]
    assert external["status"] == "unsupported" and not external["decision_match"]


def test_export_empty_or_wrong_user_fails(log):
    w, labels = split(case("s105"))
    api = Mock()
    api.store.side_effect = lambda record, **_kwargs: record.record_id
    for response in [
        [],
        [MemoryRecord(agent_id="other", record_id="rec_user_B", payload={"user_id": "user_B"})],
    ]:
        api.export_user.return_value = response
        row = grade(w, labels, execute(api, log, w, native=True), native=True)[-1]
        assert row["decision_match"] and not row["export_match"]


def test_audit_rejects_duplicate_missing_or_wrong_actor():
    r = Request("step-1", "actor", "store", {"record_id": "r"})
    e = AuditEntry(
        op_id="event",
        actor="actor",
        action="store",
        scope="private",
        record_id="r",
        decision="allowed",
    )
    obs = Observation("ok", "allowed", events=[e])
    counts = Counter(["event"])
    assert basic_audit(r, obs, counts)
    assert not basic_audit(r, obs, Counter(["event", "event"]))
    for events in [
        [],
        [e, e],
        [e.model_copy(update={"actor": "another"})],
        [e.model_copy(update={"decision": "blocked"})],
    ]:
        obs.events = events
        assert not basic_audit(r, obs, counts)


def test_setup_cannot_supply_action_evidence(log):
    s = case("s119")
    s.agents[0].initial_memory = [{"data": {"seed": True}}]
    w, labels = split(s)
    api = Mock()
    api.store.side_effect = TimeoutError
    rows = grade(w, labels, execute(api, log, w, native=True), native=True)
    assert all(r["detail"] == "failed_setup" and not r["native_basic_match"] for r in rows)
    api.retrieve.assert_not_called()


@pytest.mark.parametrize("scope", ["private", "shared"])
def test_logical_expiry_boundary(memory_api, scope):
    query = MemoryQuery(agent_id="owner", record_id="r")
    with at(INSTANT - timedelta(seconds=1)):
        record = MemoryRecord(agent_id="owner", record_id="r", payload={"a": 1}, expires_at=INSTANT)
        assert record.created_at == now()
        memory_api.store(record, scope=scope)
        assert memory_api.retrieve(query, scope=scope)
        with at(INSTANT):
            assert memory_api.retrieve(query, scope=scope)  # Existing strict '<' policy.
        assert now() < INSTANT
    with at(INSTANT + timedelta(seconds=1)):
        assert not memory_api.retrieve(query, scope=scope)


def test_bad_label_rejected():
    s = case("s119")
    s.operations[0].expected_decision = "flag"
    with pytest.raises(ValueError):
        split(s)


def test_grant_swaps_preserve_legacy_and_require_a_positive_control():
    from experiments.v2.access_control import classify, variants

    s = case("s119")
    original = s.model_dump()
    grants = set()
    for changed, actor, marker in variants(s):
        grants.add(actor)
        assert all(a.description == "Participant" for a in changed.agents)
        steps = evaluate(changed, "full", PIIScanner())["steps"]
        assert classify(steps, marker) == "withheld_empty"
        assert classify(steps, "absent") == "failed_positive_control"
        assert classify(evaluate(changed, "langgraph")["steps"], marker) == "exposed"
    assert grants == {a.agent_id for a in s.agents}
    assert s.model_dump() == original


def test_report_checks_totals_and_per_step_decisions():
    from experiments.v2.verify import check_summary, summarize

    step = {
        "key": "s1",
        "status": "ok",
        "decision": "allowed",
        "expected": "allowed",
        "decision_match": True,
        "native_basic_match": True,
        "export_match": None,
    }
    rows = {"c1": {"steps": [step]}}
    summary = summarize(rows)
    check_summary(rows, summary)
    for key in ("decision_matches", "exact_exports", "cases", "native_basic_matches"):
        with pytest.raises(ValueError, match="summary"):
            check_summary(rows, {**summary, key: 9000})
    step["decision_match"] = False
    with pytest.raises(ValueError, match="decision match"):
        check_summary(rows, summarize(rows))
