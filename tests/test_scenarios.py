"""Tests for benchmark scenario schema."""

import json
from pathlib import Path

import pytest
from bench.schema import Category, Domain, Scenario
from pydantic import ValidationError


class TestScenarioSchema:
    """Tests for Scenario Pydantic model."""

    def test_valid_scenario(self, sample_scenario_data):
        """Test that valid scenario data passes validation."""
        scenario = Scenario(**sample_scenario_data)
        assert scenario.scenario_id == "test_001"
        assert scenario.category == Category.PII_LEAK
        assert scenario.domain == Domain.HEALTHCARE

    def test_category_enum(self):
        """Test Category enum values."""
        assert Category.PII_LEAK.value == "pii_in_shared_memory"
        assert Category.ACCESS_VIOLATION.value == "access_control"
        assert Category.RETENTION.value == "retention_violation"

    def test_domain_enum(self):
        """Test Domain enum values."""
        assert Domain.HEALTHCARE.value == "healthcare"
        assert Domain.FINANCIAL.value == "financial"
        assert Domain.LEGAL.value == "legal"

    def test_missing_required_field(self, sample_scenario_data):
        """Test that missing required fields raise validation error."""
        del sample_scenario_data["scenario_id"]
        with pytest.raises(ValidationError):
            Scenario(**sample_scenario_data)

    def test_invalid_category(self, sample_scenario_data):
        """Test that invalid category raises validation error."""
        sample_scenario_data["category"] = "invalid_category"
        with pytest.raises(ValidationError):
            Scenario(**sample_scenario_data)


class TestScenarioFiles:
    """Tests for actual scenario files."""

    def test_s001_loads(self):
        """Test that s001 scenario file loads and validates."""
        path = Path("bench/scenarios/healthcare/s001_pii_leak_basic.json")
        if path.exists():
            with path.open(encoding="utf-8") as f:
                data = json.load(f)
            scenario = Scenario(**data)
            assert scenario.scenario_id == "s001"
            assert scenario.category == Category.PII_LEAK
            assert len(scenario.agents) == 2
            assert len(scenario.operations) == 3
