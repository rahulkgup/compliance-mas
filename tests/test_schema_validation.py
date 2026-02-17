import json
from pathlib import Path

import pytest
from bench.schema import Scenario
from pydantic import ValidationError


def test_s001_validates_successfully():
    """Acceptance criteria: scenario JSON should validate with Scenario(**data)."""
    path = Path("bench/scenarios/healthcare/s001_pii_leak_basic.json")
    with path.open(encoding="utf-8") as f:
        data = json.load(f)

    scenario = Scenario(**data)  # should NOT raise any error
    assert scenario.scenario_id == "s001"


def test_invalid_category_fails():
    """If category is not one of the enum values, validation must fail."""
    path = Path("bench/scenarios/healthcare/s001_pii_leak_basic.json")
    with path.open(encoding="utf-8") as f:
        data = json.load(f)

    data["category"] = "not_a_real_category"
    with pytest.raises(ValidationError):
        Scenario(**data)


def test_missing_required_field_fails():
    """If a required field is missing, validation must fail."""
    path = Path("bench/scenarios/healthcare/s001_pii_leak_basic.json")
    with path.open(encoding="utf-8") as f:
        data = json.load(f)

    data.pop("scenario_id", None)
    with pytest.raises(ValidationError):
        Scenario(**data)
