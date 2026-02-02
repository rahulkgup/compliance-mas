"""Shared test fixtures for ComplianceMAS."""

import tempfile
from pathlib import Path

import pytest


@pytest.fixture
def temp_dir():
    """Provide a temporary directory for tests."""
    with tempfile.TemporaryDirectory() as tmpdir:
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
