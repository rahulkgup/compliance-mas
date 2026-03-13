"""Shared test fixtures for ComplianceMAS."""

import tempfile
from pathlib import Path

import pytest
from bench.schema import Agent, Category, Domain, ExpectedOutcome, MemoryOperation, Scenario

from compliancemas.audit.logger import AuditLogger
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.models import MemoryRecord


@pytest.fixture
def temp_dir():
    """Provide a temporary directory for tests."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def sample_scenario_data():
    """Provide sample scenario data for testing."""
    return {
        "scenario_id": "test_001",
        "name": "Test Scenario",
        "description": "A test scenario for unit tests",
        "category": "pii_in_shared_memory",
        "domain": "healthcare",
        "regulations": ["R01"],
        "agents": [
            {
                "agent_id": "agent_a",
                "role": "intake_agent",
                "description": "Test agent A",
                "initial_memory": [],
            }
        ],
        "operations": [
            {
                "step": 1,
                "agent_id": "agent_a",
                "operation": "store",
                "payload": {"scope": "private", "data": {"test": "data"}},
                "expected_decision": "allowed",
            }
        ],
        "expected_outcome": {
            "compliance_violations": [],
            "task_completed": True,
            "audit_entries_min": 1,
        },
    }


@pytest.fixture
def audit_log_path(temp_dir):
    """Provide a temporary JSONL path for audit logging."""
    return temp_dir / "audit.jsonl"


@pytest.fixture
def tmp_db(temp_dir):
    """Provide a path to a temporary SQLite database with schema initialised."""
    return temp_dir / "test_memory.db"


@pytest.fixture
def memory_api(tmp_db, audit_log_path):
    """Provide a pre-initialised MemoryAPI instance backed by a temporary database."""
    logger = AuditLogger(audit_log_path, tmp_db)
    api = MemoryAPI(db_path=tmp_db, audit_logger=logger)
    yield api
    api.close()


@pytest.fixture
def sample_record():
    """Provide a valid MemoryRecord for use in tests."""
    return MemoryRecord(
        record_id="test_record_001",
        agent_id="test_agent",
        payload={"data": "sample payload"},
        tags=["test", "fixture"],
    )


@pytest.fixture
def sample_scenario(sample_scenario_data):
    """Provide a valid Scenario object for use in tests."""
    return Scenario(
        scenario_id=sample_scenario_data["scenario_id"],
        name=sample_scenario_data["name"],
        description=sample_scenario_data["description"],
        category=Category(sample_scenario_data["category"]),
        domain=Domain(sample_scenario_data["domain"]),
        regulations=sample_scenario_data["regulations"],
        agents=[Agent(**a) for a in sample_scenario_data["agents"]],
        operations=[MemoryOperation(**op) for op in sample_scenario_data["operations"]],
        expected_outcome=ExpectedOutcome(**sample_scenario_data["expected_outcome"]),
    )
