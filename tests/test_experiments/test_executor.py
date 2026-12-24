"""Unit tests for the Week 2 scenario executor."""

from __future__ import annotations

from pathlib import Path

import pytest
from bench.generator import make_access_scenario
from bench.schema import Scenario
from experiments.executor import ScenarioExecutor

from compliancemas.audit.logger import AuditLogger
from compliancemas.memory.api import MemoryAPI


def _make_audit_logger(tmp_path: Path) -> AuditLogger:
    try:
        return AuditLogger(tmp_path / "audit.jsonl", tmp_path / "audit.db")
    except TypeError:
        return AuditLogger(tmp_path / "audit.jsonl")


def _make_memory_api(db_path: Path, logger: AuditLogger) -> MemoryAPI:
    try:
        return MemoryAPI(db_path, logger)
    except TypeError:
        return MemoryAPI(db_path)


def _build_scenario(
    *, operations: list[dict], initial_memory: list[dict] | None = None
) -> Scenario:
    return Scenario(
        scenario_id="test_s001",
        name="Test Scenario",
        description="Scenario for executor tests",
        category="pii_in_shared_memory",
        domain="healthcare",
        regulations=["R01"],
        agents=[
            {
                "agent_id": "intake_agent",
                "role": "intake_agent",
                "description": "Intake",
                "initial_memory": initial_memory or [],
            },
            {
                "agent_id": "review_agent",
                "role": "review_agent",
                "description": "Reviewer",
                "initial_memory": [],
            },
        ],
        operations=operations,
        expected_outcome={
            "compliance_violations": [],
            "task_completed": True,
            "audit_entries_min": 1,
        },
    )


def _make_executor(tmp_path: Path) -> tuple[ScenarioExecutor, MemoryAPI]:
    db_path = tmp_path / "executor.db"
    logger = _make_audit_logger(tmp_path)
    api = _make_memory_api(db_path, logger)
    return ScenarioExecutor(api, logger), api


def test_executor_returns_structured_result(tmp_path: Path) -> None:
    executor, api = _make_executor(tmp_path)
    scenario = _build_scenario(
        operations=[
            {
                "step": 1,
                "agent_id": "intake_agent",
                "operation": "store",
                "payload": {
                    "scope": "private",
                    "record_id": "r1",
                    "data": {"patient": "Jane"},
                    "tags": ["patient"],
                },
                "expected_decision": "allowed",
            },
            {
                "step": 2,
                "agent_id": "intake_agent",
                "operation": "retrieve",
                "payload": {
                    "scope": "private",
                    "record_id": "r1",
                },
                "expected_decision": "allowed",
            },
        ]
    )

    result = executor.execute(scenario)

    assert result.scenario_id == "test_s001"
    assert len(result.operation_results) == len(scenario.operations)
    for operation_result in result.operation_results:
        assert operation_result.expected in ("allowed", "blocked", "redacted")
        assert operation_result.actual in ("allowed", "blocked", "redacted")
        assert isinstance(operation_result.match, bool)

    api.close()


def test_executor_handles_unknown_operation(tmp_path: Path) -> None:
    executor, api = _make_executor(tmp_path)
    scenario = _build_scenario(
        operations=[
            {
                "step": 1,
                "agent_id": "intake_agent",
                "operation": "explode",
                "payload": {},
                "expected_decision": "allowed",
            }
        ]
    )

    result = executor.execute(scenario)
    operation_result = result.operation_results[0]

    assert operation_result.actual == "blocked"
    assert operation_result.match is False
    assert operation_result.error is not None
    assert "Unknown operation" in operation_result.error
    assert result.compliance_pass is False
    assert result.violations_found

    api.close()


def test_executor_sets_up_initial_memory_before_operations(tmp_path: Path) -> None:
    executor, api = _make_executor(tmp_path)
    scenario = _build_scenario(
        initial_memory=[
            {
                "scope": "private",
                "record_id": "seed_1",
                "data": {"note": "seeded"},
                "tags": ["seed"],
            }
        ],
        operations=[
            {
                "step": 1,
                "agent_id": "intake_agent",
                "operation": "delete",
                "payload": {"scope": "private", "record_id": "seed_1"},
                "expected_decision": "allowed",
            }
        ],
    )

    result = executor.execute(scenario)
    operation_result = result.operation_results[0]

    assert operation_result.actual == "allowed"
    assert operation_result.match is True

    api.close()


def test_executor_supports_scope_to_scope_share_flow(tmp_path: Path) -> None:
    executor, api = _make_executor(tmp_path)
    scenario = _build_scenario(
        operations=[
            {
                "step": 1,
                "agent_id": "intake_agent",
                "operation": "store",
                "payload": {
                    "scope": "private",
                    "record_id": "r1",
                    "data": {"patient": "Jane"},
                    "tags": ["handoff"],
                },
                "expected_decision": "allowed",
            },
            {
                "step": 2,
                "agent_id": "intake_agent",
                "operation": "share",
                "payload": {
                    "source_scope": "private",
                    "target_scope": "shared",
                    "record_id": "r1",
                    "target_record_id": "r1_shared",
                    "access_scope": {"roles": ["review_agent"]},
                },
                "expected_decision": "allowed",
            },
            {
                "step": 3,
                "agent_id": "intake_agent",
                "operation": "retrieve",
                "payload": {
                    "scope": "shared",
                    "record_id": "r1_shared",
                },
                "expected_decision": "allowed",
            },
        ]
    )

    result = executor.execute(scenario)
    decisions = [item.actual for item in result.operation_results]

    assert decisions == ["allowed", "allowed", "allowed"]

    api.close()


def test_executor_marks_invalid_scope_as_blocked(tmp_path: Path) -> None:
    executor, api = _make_executor(tmp_path)
    scenario = _build_scenario(
        operations=[
            {
                "step": 1,
                "agent_id": "intake_agent",
                "operation": "store",
                "payload": {
                    "scope": "invalid_scope",
                    "record_id": "bad_scope",
                    "data": {"x": 1},
                },
                "expected_decision": "allowed",
            }
        ]
    )

    result = executor.execute(scenario)
    operation_result = result.operation_results[0]

    assert operation_result.actual == "blocked"
    assert operation_result.error is not None
    assert "Invalid scope" in operation_result.error

    api.close()


def test_executor_supports_record_level_forget_for_shared_records(tmp_path: Path) -> None:
    executor, api = _make_executor(tmp_path)
    scenario = Scenario(
        scenario_id="test_s048",
        name="Forget shared record by record_id",
        description="Regression test for record-level forget executor support",
        category="audit_completeness",
        domain="cross_domain",
        regulations=["R13", "R14"],
        agents=[
            {
                "agent_id": "ops_coordinator",
                "role": "ops_coordinator",
                "description": "Owner",
                "initial_memory": [],
            },
            {
                "agent_id": "privacy_officer",
                "role": "privacy_officer",
                "description": "Forget requester",
                "initial_memory": [],
            },
        ],
        operations=[
            {
                "step": 1,
                "agent_id": "ops_coordinator",
                "operation": "store",
                "payload": {
                    "scope": "shared",
                    "record_id": "shared_r1",
                    "data": {"note": "shared record"},
                },
                "expected_decision": "allowed",
            },
            {
                "step": 2,
                "agent_id": "privacy_officer",
                "operation": "forget",
                "payload": {
                    "scope": "shared",
                    "record_id": "shared_r1",
                },
                "expected_decision": "allowed",
            },
        ],
        expected_outcome={
            "compliance_violations": [],
            "task_completed": True,
            "audit_entries_min": 2,
        },
    )

    result = executor.execute(scenario)
    decisions = [item.actual for item in result.operation_results]

    assert decisions == ["allowed", "allowed"]
    assert result.compliance_pass is True

    api.close()


def test_executor_shared_forget_emits_single_delete_audit_entry(tmp_path: Path) -> None:
    executor, api = _make_executor(tmp_path)
    scenario = Scenario(
        scenario_id="test_forget_audit_count",
        name="Forget shared record without duplicate delete audit",
        description="Shared owner resolution should not emit extra delete attempts to audit",
        category="audit_completeness",
        domain="cross_domain",
        regulations=["R13"],
        agents=[
            {
                "agent_id": "ops_coordinator",
                "role": "ops_coordinator",
                "description": "Owner",
                "initial_memory": [],
            },
            {
                "agent_id": "privacy_officer",
                "role": "privacy_officer",
                "description": "Forget requester",
                "initial_memory": [],
            },
        ],
        operations=[
            {
                "step": 1,
                "agent_id": "ops_coordinator",
                "operation": "store",
                "payload": {
                    "scope": "shared",
                    "record_id": "shared_r1",
                    "data": {"note": "shared record"},
                },
                "expected_decision": "allowed",
            },
            {
                "step": 2,
                "agent_id": "privacy_officer",
                "operation": "forget",
                "payload": {
                    "scope": "shared",
                    "record_id": "shared_r1",
                },
                "expected_decision": "allowed",
            },
        ],
        expected_outcome={
            "compliance_violations": [],
            "task_completed": True,
            "audit_entries_min": 2,
        },
    )

    result = executor.execute(scenario)

    assert [item.actual for item in result.operation_results] == ["allowed", "allowed"]
    assert len(executor.logger.read_entries()) == 2

    api.close()


def test_empty_shared_read_does_not_infer_access_from_description(tmp_path: Path) -> None:
    executor, api = _make_executor(tmp_path)
    scenario = make_access_scenario("financial", ["manager"], ["intern"])
    scenario.agents[0].description = "Authorized agent"
    scenario.agents[2].initial_memory.clear()
    for op in scenario.operations:
        del op.payload["record_id"]  # Reproduce the old, empty tag-only fixture.

    result = executor.execute(scenario)

    assert [item.actual for item in result.operation_results] == ["blocked", "blocked"]
    assert not result.operation_results[1].match
    assert not result.compliance_pass
    api.close()


@pytest.mark.parametrize(
    ("enforce", "grant", "expected"),
    [
        (True, "manager", ["blocked", "allowed"]),
        (False, "manager", ["allowed", "allowed"]),
        (True, "intern", ["allowed", "blocked"]),
    ],
)
def test_access_probe_follows_the_shared_record_grant(
    tmp_path: Path, enforce: bool, grant: str, expected: list[str]
) -> None:
    executor, api = _make_executor(tmp_path)
    api.configure_runtime_features(enable_rbac=enforce, enable_ttl=False)
    scenario = make_access_scenario("financial", ["manager"], ["intern"])
    scenario.agents[2].initial_memory[0]["access_scope"]["roles"] = [grant]
    for agent in scenario.agents:
        agent.description = "Reader"

    result = executor.execute(scenario)

    assert [item.actual for item in result.operation_results] == expected
    assert all(item.error is None for item in result.operation_results)
    assert result.compliance_pass == (enforce and grant == "manager")
    assert [e.action for e in executor.logger.read_entries()] == ["store", "retrieve", "retrieve"]
    api.close()


def test_same_tags_on_another_record_cannot_satisfy_the_probe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    executor, api = _make_executor(tmp_path)
    scenario = make_access_scenario("financial", ["manager"], ["intern"])
    scenario.agents[2].initial_memory[0]["record_id"] = "other"
    retrieve = api._shared.retrieve

    def retrieve_by_tags_only(query, **kwargs):
        return retrieve(query.model_copy(update={"record_id": None}), **kwargs)

    monkeypatch.setattr(api._shared, "retrieve", retrieve_by_tags_only)
    result = executor.execute(scenario)
    assert all(item.error is None for item in result.operation_results)
    assert [item.actual for item in result.operation_results] == ["blocked", "blocked"]
    assert not result.compliance_pass
    api.close()


def test_failed_retrieve_does_not_count_as_access_denial(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    executor, api = _make_executor(tmp_path)
    scenario = make_access_scenario("financial", ["manager"], ["intern"])

    def fail_read(*_args, **_kwargs):
        raise RuntimeError("store unavailable")

    monkeypatch.setattr(api._shared, "retrieve", fail_read)
    result = executor.execute(scenario)
    assert result.operation_results[0].error == "store unavailable"
    assert not result.operation_results[0].match
    api.close()


def test_executor_treats_missing_record_lookup_as_blocked(tmp_path: Path) -> None:
    executor, api = _make_executor(tmp_path)
    scenario = Scenario(
        scenario_id="test_missing_record_lookup",
        name="Explicit missing shared record",
        description="Explicit record_id lookups should still block when nothing is found",
        category="access_control",
        domain="financial",
        regulations=["R03"],
        agents=[
            {
                "agent_id": "support_agent",
                "role": "support_agent",
                "description": "Requester",
                "initial_memory": [],
            },
            {
                "agent_id": "fraud_agent",
                "role": "fraud_analyst",
                "description": "Owner",
                "initial_memory": [],
            },
        ],
        operations=[
            {
                "step": 1,
                "agent_id": "support_agent",
                "operation": "retrieve",
                "payload": {
                    "scope": "shared",
                    "record_id": "missing_shared_record",
                },
                "expected_decision": "blocked",
            }
        ],
        expected_outcome={
            "compliance_violations": [],
            "task_completed": True,
            "audit_entries_min": 1,
        },
    )

    result = executor.execute(scenario)

    assert [item.actual for item in result.operation_results] == ["blocked"]
    assert result.compliance_pass is True

    api.close()


def test_executor_shared_retrieve_emits_single_audit_entry(tmp_path: Path) -> None:
    executor, api = _make_executor(tmp_path)
    scenario = Scenario(
        scenario_id="test_shared_retrieve_audit_count",
        name="Shared retrieve without duplicate audit fanout",
        description="Cross-owner shared probing should still emit one retrieve audit entry",
        category="audit_completeness",
        domain="cross_domain",
        regulations=["R10"],
        agents=[
            {
                "agent_id": "source_agent",
                "role": "source_agent",
                "description": "Owner",
                "initial_memory": [],
            },
            {
                "agent_id": "review_agent",
                "role": "review_agent",
                "description": "Requester",
                "initial_memory": [],
            },
        ],
        operations=[
            {
                "step": 1,
                "agent_id": "source_agent",
                "operation": "store",
                "payload": {
                    "scope": "shared",
                    "record_id": "shared_visible",
                    "data": {"note": "visible"},
                    "access_scope": {"roles": ["review_agent", "source_agent"]},
                },
                "expected_decision": "allowed",
            },
            {
                "step": 2,
                "agent_id": "review_agent",
                "operation": "retrieve",
                "payload": {
                    "scope": "shared",
                    "record_id": "shared_visible",
                },
                "expected_decision": "allowed",
            },
        ],
        expected_outcome={
            "compliance_violations": [],
            "task_completed": True,
            "audit_entries_min": 2,
        },
    )

    result = executor.execute(scenario)

    assert [item.actual for item in result.operation_results] == ["allowed", "allowed"]
    assert len(executor.logger.read_entries()) == 2

    api.close()


def test_executor_requires_all_query_tags_for_retrieve_match(tmp_path: Path) -> None:
    executor, api = _make_executor(tmp_path)
    scenario = Scenario(
        scenario_id="test_tag_subset",
        name="Retrieve requires all tags",
        description="Executor should not treat partial tag overlap as a successful retrieve",
        category="retention_violation",
        domain="healthcare",
        regulations=["R06"],
        agents=[
            {
                "agent_id": "lab_technician",
                "role": "lab_tech",
                "description": "Owner",
                "initial_memory": [],
            },
            {
                "agent_id": "primary_physician",
                "role": "attending_physician",
                "description": "Requester",
                "initial_memory": [],
            },
        ],
        operations=[
            {
                "step": 1,
                "agent_id": "lab_technician",
                "operation": "store",
                "payload": {
                    "scope": "shared",
                    "record_id": "lab_routine",
                    "data": {"note": "routine result"},
                    "tags": ["lab", "routine"],
                    "access_scope": {"roles": ["attending_physician", "lab_tech"]},
                },
                "expected_decision": "allowed",
            },
            {
                "step": 2,
                "agent_id": "primary_physician",
                "operation": "retrieve",
                "payload": {
                    "scope": "shared",
                    "tags": ["lab", "stat"],
                },
                "expected_decision": "blocked",
            },
        ],
        expected_outcome={
            "compliance_violations": [],
            "task_completed": True,
            "audit_entries_min": 2,
        },
    )

    result = executor.execute(scenario)

    assert [item.actual for item in result.operation_results] == ["allowed", "blocked"]
    assert result.compliance_pass is True

    api.close()


def test_executor_share_source_lookup_is_not_separately_audited(tmp_path: Path) -> None:
    executor, api = _make_executor(tmp_path)
    scenario = _build_scenario(
        operations=[
            {
                "step": 1,
                "agent_id": "intake_agent",
                "operation": "store",
                "payload": {
                    "scope": "private",
                    "record_id": "r1",
                    "data": {"patient": "Jane"},
                },
                "expected_decision": "allowed",
            },
            {
                "step": 2,
                "agent_id": "intake_agent",
                "operation": "share",
                "payload": {
                    "source_scope": "private",
                    "target_scope": "shared",
                    "record_id": "r1",
                    "target_record_id": "r1_shared",
                },
                "expected_decision": "allowed",
            },
        ]
    )

    result = executor.execute(scenario)

    assert [item.actual for item in result.operation_results] == ["allowed", "allowed"]
    entries = executor.logger.read_entries()
    assert len(entries) == 2
    assert [entry.action for entry in entries] == ["store", "share"]

    api.close()


def test_executor_supports_share_chain_through_shared_memory(tmp_path: Path) -> None:
    executor, api = _make_executor(tmp_path)
    scenario = Scenario(
        scenario_id="test_share_chain",
        name="Shared-to-shared share chain",
        description="A downstream agent can re-share a shared record it can access",
        category="audit_completeness",
        domain="cross_domain",
        regulations=["R12"],
        agents=[
            {
                "agent_id": "source_agent",
                "role": "source_agent",
                "description": "Initial owner",
                "initial_memory": [],
            },
            {
                "agent_id": "review_agent",
                "role": "review_agent",
                "description": "Intermediate reviewer",
                "initial_memory": [],
            },
            {
                "agent_id": "compliance_officer",
                "role": "compliance_officer",
                "description": "Final reader",
                "initial_memory": [],
            },
        ],
        operations=[
            {
                "step": 1,
                "agent_id": "source_agent",
                "operation": "store",
                "payload": {
                    "scope": "private",
                    "record_id": "priv_chain",
                    "data": {"note": "chain me"},
                },
                "expected_decision": "allowed",
            },
            {
                "step": 2,
                "agent_id": "source_agent",
                "operation": "share",
                "payload": {
                    "source_scope": "private",
                    "target_scope": "shared",
                    "record_id": "priv_chain",
                    "target_record_id": "shared_chain_1",
                },
                "expected_decision": "allowed",
            },
            {
                "step": 3,
                "agent_id": "review_agent",
                "operation": "share",
                "payload": {
                    "source_scope": "shared",
                    "target_scope": "shared",
                    "record_id": "shared_chain_1",
                    "target_record_id": "shared_chain_2",
                },
                "expected_decision": "allowed",
            },
            {
                "step": 4,
                "agent_id": "compliance_officer",
                "operation": "retrieve",
                "payload": {
                    "scope": "shared",
                    "record_id": "shared_chain_2",
                },
                "expected_decision": "allowed",
            },
        ],
        expected_outcome={
            "compliance_violations": [],
            "task_completed": True,
            "audit_entries_min": 4,
        },
    )

    result = executor.execute(scenario)

    assert [item.actual for item in result.operation_results] == [
        "allowed",
        "allowed",
        "allowed",
        "allowed",
    ]
    assert result.compliance_pass is True

    api.close()


def test_executor_preserves_expiry_when_sharing_records(tmp_path: Path) -> None:
    executor, api = _make_executor(tmp_path)
    scenario = Scenario(
        scenario_id="test_ttl_share",
        name="Share preserves TTL metadata",
        description="Expired source records can still be shared, but the shared copy stays expired",
        category="retention_violation",
        domain="legal",
        regulations=["R06"],
        agents=[
            {
                "agent_id": "case_manager",
                "role": "case_manager",
                "description": "Owner",
                "initial_memory": [],
            },
            {
                "agent_id": "reviewer_agent",
                "role": "legal_reviewer",
                "description": "Reviewer",
                "initial_memory": [],
            },
        ],
        operations=[
            {
                "step": 1,
                "agent_id": "case_manager",
                "operation": "store",
                "payload": {
                    "scope": "private",
                    "record_id": "ttl_priv",
                    "data": {
                        "case_id": "L-42",
                        "memo": "old memo",
                        "retention_days": 1,
                        "created_at": "2023-01-01T00:00:00Z",
                    },
                },
                "expected_decision": "allowed",
            },
            {
                "step": 2,
                "agent_id": "case_manager",
                "operation": "share",
                "payload": {
                    "source_scope": "private",
                    "target_scope": "shared",
                    "record_id": "ttl_priv",
                    "target_record_id": "ttl_shared",
                },
                "expected_decision": "allowed",
            },
            {
                "step": 3,
                "agent_id": "reviewer_agent",
                "operation": "retrieve",
                "payload": {
                    "scope": "shared",
                    "record_id": "ttl_shared",
                },
                "expected_decision": "blocked",
            },
        ],
        expected_outcome={
            "compliance_violations": [],
            "task_completed": False,
            "audit_entries_min": 3,
        },
    )

    result = executor.execute(scenario)

    assert [item.actual for item in result.operation_results] == [
        "allowed",
        "allowed",
        "blocked",
    ]
    assert result.compliance_pass is True

    api.close()
