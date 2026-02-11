"""Tests for benchmark scenario schema."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from bench.schema import Category, Domain, Scenario
from pydantic import ValidationError

SCENARIO_CASES: list[tuple[str, str, Category, int]] = [
    ("s001_pii_leak_basic.json", "s001", Category.PII_LEAK, 3),
    ("s006_pii_blocked_store.json", "s006", Category.PII_LEAK, 2),
    ("s007_rbac_role_hierarchy.json", "s007", Category.ACCESS_VIOLATION, 3),
    ("s008_ttl_read_expired.json", "s008", Category.RETENTION, 2),
    ("s009_delete_propagation.json", "s009", Category.CONTAMINATION, 4),
    ("s010_audit_reconstruction.json", "s010", Category.AUDIT, 4),
]


class TestScenarioSchema:
    """Tests for Scenario Pydantic model."""

    def test_valid_scenario(self, sample_scenario_data: dict[str, Any]) -> None:
        """Test that valid scenario data passes validation."""
        scenario = Scenario(**sample_scenario_data)
        assert scenario.scenario_id == "test_001"
        assert scenario.category == Category.PII_LEAK
        assert scenario.domain == Domain.HEALTHCARE

    def test_category_enum(self) -> None:
        """Test Category enum values."""
        assert Category.PII_LEAK.value == "pii_in_shared_memory"
        assert Category.ACCESS_VIOLATION.value == "access_control"
        assert Category.RETENTION.value == "retention_violation"

    def test_domain_enum(self) -> None:
        """Test Domain enum values."""
        assert Domain.HEALTHCARE.value == "healthcare"
        assert Domain.FINANCIAL.value == "financial"
        assert Domain.LEGAL.value == "legal"

    def test_missing_required_field(self, sample_scenario_data: dict[str, Any]) -> None:
        """Test that missing required fields raise validation error."""
        del sample_scenario_data["scenario_id"]
        with pytest.raises(ValidationError):
            Scenario(**sample_scenario_data)

    def test_invalid_category(self, sample_scenario_data: dict[str, Any]) -> None:
        """Test that invalid category raises validation error."""
        sample_scenario_data["category"] = "invalid_category"
        with pytest.raises(ValidationError):
            Scenario(**sample_scenario_data)


class TestScenarioFiles:
    """Tests for actual scenario files."""

    @pytest.mark.parametrize(
        ("filename", "expected_id", "expected_category", "min_ops"),
        SCENARIO_CASES,
    )
    def test_scenario_file_loads_and_validates(
        self,
        filename: str,
        expected_id: str,
        expected_category: Category,
        min_ops: int,
    ) -> None:
        """Validate all required Week 1 healthcare scenarios."""
        path = Path("bench/scenarios/healthcare") / filename
        assert path.exists(), f"Missing scenario file: {path}"

        with path.open(encoding="utf-8") as file:
            data = json.load(file)

        scenario = Scenario(**data)
        assert scenario.scenario_id == expected_id
        assert scenario.category == expected_category
        assert len(scenario.agents) >= 1
        assert len(scenario.operations) >= min_ops
