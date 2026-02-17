"""Shared test fixtures for ComplianceMAS."""

from __future__ import annotations

import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest


@pytest.fixture
def temp_dir() -> Iterator[Path]:
    """Provide a temporary directory for tests."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def sample_scenario_data() -> dict[str, Any]:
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
