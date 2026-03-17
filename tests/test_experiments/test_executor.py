"""Unit tests for the Week 2 scenario executor."""

from __future__ import annotations

from pathlib import Path

from bench.schema import Scenario
from experiments.executor import ScenarioExecutor

from compliancemas.audit.logger import AuditLogger
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.models import MemoryQuery, MemoryRecord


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


def test_executor_flags_missing_audit_entries(tmp_path: Path) -> None:
    """Audit completeness should fail when runtime audit logging is disabled."""
    logger = _make_audit_logger(tmp_path)
    api = MemoryAPI(tmp_path / "no_audit.db", logger, enable_audit=False)
    executor = ScenarioExecutor(api, logger)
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
            }
        ]
    )

    try:
        result = executor.execute(scenario)
        assert result.compliance_pass is False
        assert any("Audit entries below minimum" in item for item in result.violations_found)
    finally:
        api.close()


def test_memory_api_can_disable_shared_rbac_enforcement(tmp_path: Path) -> None:
    """Disabling RBAC should allow shared retrievals that access scopes would block."""
    logger = _make_audit_logger(tmp_path)
    api = MemoryAPI(tmp_path / "no_rbac.db", logger, enable_rbac=False)

    try:
        api.store(
            MemoryRecord(
                record_id="shared_secret",
                agent_id="owner_agent",
                payload={"data": "secret"},
            ),
            scope="shared",
            access={"agents": ["owner_agent"], "roles": ["admin"]},
        )

        results = api.retrieve(
            MemoryQuery(agent_id="owner_agent", record_id="shared_secret"),
            scope="shared",
            requester_role="intern",
            requester_id="other_agent",
        )
        assert len(results) == 1
        assert results[0].record_id == "shared_secret"
    finally:
        api.close()
