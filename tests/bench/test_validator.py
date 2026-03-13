import pytest
from bench.validator import cross_ref_checks


def test_validator_invalid_expected_decision():
    data = {
        "agents": [{"agent_id": "a1"}],
        "operations": [
            {
                "step": 1,
                "agent_id": "a1",
                "operation": "store",
                "expected_decision": "maybe"
            }
        ],
        "regulations": ["R01"]
    }

    with pytest.raises(ValueError) as excinfo:
        cross_ref_checks(data, "s999")

    msg = str(excinfo.value)

    # Expected acceptance criteria format
    assert "has invalid expected_decision 'maybe'" in msg
    assert "Must be one of" in msg
    assert "operations.step=1.expected_decision" in msg
    assert "agent_id" not in msg  # Should not mention agent_id
