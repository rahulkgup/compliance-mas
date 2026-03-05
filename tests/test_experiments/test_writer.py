"""Unit tests for experiment results writer."""

from __future__ import annotations

import csv
import json
from datetime import UTC, datetime
from pathlib import Path

from experiments.executor import OperationResult, ScenarioResult
from experiments.writer import write_results


def _sample_results() -> list[ScenarioResult]:
    first = ScenarioResult(
        scenario_id="s001",
        name="PII Leak: SSN in Shared Memory",
        category="pii_in_shared_memory",
        domain="healthcare",
        operation_results=[
            OperationResult(
                step=1,
                operation="store",
                expected="blocked",
                actual="blocked",
                match=True,
            ),
            OperationResult(
                step=2,
                operation="retrieve",
                expected="allowed",
                actual="allowed",
                match=True,
            ),
        ],
        compliance_pass=True,
        violations_found=[],
    )

    second = ScenarioResult(
        scenario_id="s002",
        name="Access Violation: Unauthorized Read",
        category="access_control",
        domain="financial",
        operation_results=[
            OperationResult(
                step=1,
                operation="retrieve",
                expected="allowed",
                actual="allowed",
                match=True,
            ),
            OperationResult(
                step=2,
                operation="retrieve",
                expected="blocked",
                actual="allowed",
                match=False,
            ),
            OperationResult(
                step=3,
                operation="delete",
                expected="allowed",
                actual="blocked",
                match=False,
                error="record not found",
            ),
        ],
        compliance_pass=False,
        violations_found=[
            "Step 2: expected blocked, got allowed",
            "Step 3: expected allowed, got blocked",
        ],
    )

    return [first, second]


def test_write_results_outputs_json_and_csv(tmp_path: Path) -> None:
    out_dir = tmp_path / "runs" / "test"
    results = _sample_results()

    write_results(
        out_dir,
        results,
        run_id="week2_001",
        baseline="full",
        timestamp=datetime(2026, 2, 21, 10, 0, tzinfo=UTC),
    )

    results_path = out_dir / "results.json"
    summary_path = out_dir / "summary.csv"

    assert results_path.exists()
    assert summary_path.exists()

    with results_path.open(encoding="utf-8") as file:
        payload = json.load(file)

    assert payload["run_id"] == "week2_001"
    assert payload["timestamp"] == "2026-02-21T10:00:00Z"
    assert payload["baseline"] == "full"
    assert payload["total_scenarios"] == 2
    assert payload["passed"] == 1
    assert payload["failed"] == 1
    assert len(payload["scenarios"]) == 2
    assert "operation_results" in payload["scenarios"][0]
    assert payload["scenarios"][0]["operation_results"][0]["operation"] == "store"

    with summary_path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))

    assert len(rows) == 2
    assert "compliance_pass" in rows[0]
    assert rows[0]["scenario_id"] == "s001"
    assert rows[0]["num_operations"] == "2"
    assert rows[0]["num_passed"] == "2"
    assert rows[0]["num_failed"] == "0"
    assert rows[1]["scenario_id"] == "s002"
    assert rows[1]["num_operations"] == "3"
    assert rows[1]["num_passed"] == "1"
    assert rows[1]["num_failed"] == "2"
    assert "Step 2: expected blocked, got allowed" in rows[1]["violations"]


def test_write_results_handles_empty_result_set(tmp_path: Path) -> None:
    out_dir = tmp_path / "runs" / "empty"

    write_results(out_dir, [], run_id="empty_run", baseline="none")

    payload = json.loads((out_dir / "results.json").read_text(encoding="utf-8"))
    rows = list(csv.DictReader((out_dir / "summary.csv").open(encoding="utf-8")))

    assert payload["run_id"] == "empty_run"
    assert payload["baseline"] == "none"
    assert payload["total_scenarios"] == 0
    assert payload["passed"] == 0
    assert payload["failed"] == 0
    assert payload["scenarios"] == []
    assert rows == []
