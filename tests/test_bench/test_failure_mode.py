"""Unit tests for failure_mode field in Scenario schema."""

import pytest
from bench.schema import (
    Agent,
    Category,
    Domain,
    ExpectedOutcome,
    FailureMode,
    MemoryOperation,
    Scenario,
)


def make_scenario(failure_mode=None):
    """Helper to create a valid scenario."""
    data = {
        "scenario_id": "test_001",
        "name": "Test Scenario",
        "description": "Test",
        "category": Category.PII_LEAK,
        "domain": Domain.HEALTHCARE,
        "regulations": ["R01"],
        "agents": [Agent(agent_id="a1", role="intake_agent", description="Test")],
        "operations": [
            MemoryOperation(
                step=1,
                agent_id="a1",
                operation="store",
                payload={"scope": "private", "data": {"x": 1}},
                expected_decision="allowed",
            )
        ],
        "expected_outcome": ExpectedOutcome(
            compliance_violations=[], task_completed=True, audit_entries_min=1
        ),
    }
    if failure_mode is not None:
        data["failure_mode"] = failure_mode
    return Scenario(**data)


def test_failure_mode_defaults_to_none():
    """failure_mode is optional and defaults to None."""
    s = make_scenario()
    assert s.failure_mode is None


def test_failure_mode_valid_value():
    """failure_mode accepts valid enum values."""
    s = make_scenario(failure_mode=FailureMode.PII_LEAKAGE)
    assert s.failure_mode == FailureMode.PII_LEAKAGE


def test_all_failure_modes_valid():
    """All 13 failure mode values are accepted."""
    for mode in FailureMode:
        s = make_scenario(failure_mode=mode)
        assert s.failure_mode == mode


def test_failure_mode_invalid_raises():
    """Invalid failure_mode raises ValidationError."""
    import pydantic

    with pytest.raises(pydantic.ValidationError):
        make_scenario(failure_mode="invalid_mode")


def test_failure_mode_enum_has_13_values():
    """FailureMode enum has exactly 13 values."""
    assert len(FailureMode) == 13
