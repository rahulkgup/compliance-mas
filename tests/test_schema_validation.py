import json
import pytest
from bench.schema import Scenario

def test_s001_validates_successfully():
    """Acceptance criteria: scenario JSON should validate with Scenario(**data)."""
    with open("bench/scenarios/healthcare/s001_pii_leak_basic.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    scenario = Scenario(**data)  # should NOT raise any error
    assert scenario.scenario_id  # basic sanity check


def test_invalid_category_fails():
    """If category is not one of the enum values, validation must fail."""
    with open("bench/scenarios/healthcare/s001_pii_leak_basic.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    data["category"] = "not_a_real_category"

    with pytest.raises(Exception):
        Scenario(**data)


def test_missing_required_field_fails():
    """If a required field is missing, validation must fail."""
    with open("bench/scenarios/healthcare/s001_pii_leak_basic.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    data.pop("scenario_id", None)

    with pytest.raises(Exception):
        Scenario(**data)
