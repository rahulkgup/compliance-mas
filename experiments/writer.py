"""Results writer utilities for experiment execution."""

from __future__ import annotations

import csv
import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from experiments.executor import ScenarioResult

SUMMARY_FIELDS = (
    "scenario_id",
    "name",
    "category",
    "domain",
    "compliance_pass",
    "num_operations",
    "num_passed",
    "num_failed",
    "violations",
)


def write_results(
    out_dir: Path,
    results: list[ScenarioResult],
    *,
    run_id: str = "week2_001",
    baseline: str = "full",
    timestamp: datetime | None = None,
) -> None:
    """Write structured execution outputs (results.json + summary.csv)."""
    out_dir.mkdir(parents=True, exist_ok=True)

    serialized = [_scenario_to_dict(result) for result in results]
    passed = sum(1 for result in results if result.compliance_pass)
    failed = len(results) - passed

    results_payload = {
        "run_id": run_id,
        "timestamp": _timestamp_str(timestamp),
        "baseline": baseline,
        "total_scenarios": len(results),
        "passed": passed,
        "failed": failed,
        "scenarios": serialized,
    }

    results_path = out_dir / "results.json"
    with results_path.open("w", encoding="utf-8") as file:
        json.dump(results_payload, file, indent=2)

    summary_path = out_dir / "summary.csv"
    with summary_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=SUMMARY_FIELDS)
        writer.writeheader()
        for result in results:
            writer.writerow(_summary_row(result))


def _scenario_to_dict(result: ScenarioResult) -> dict[str, Any]:
    operation_results = [asdict(op_result) for op_result in result.operation_results]
    return {
        "scenario_id": result.scenario_id,
        "name": result.name,
        "category": result.category,
        "domain": result.domain,
        "compliance_pass": result.compliance_pass,
        "violations_found": result.violations_found,
        "operation_results": operation_results,
    }


def _summary_row(result: ScenarioResult) -> dict[str, str]:
    num_operations = len(result.operation_results)
    num_passed = sum(1 for op_result in result.operation_results if op_result.match)
    num_failed = num_operations - num_passed

    return {
        "scenario_id": result.scenario_id,
        "name": result.name,
        "category": result.category,
        "domain": result.domain,
        "compliance_pass": str(result.compliance_pass).lower(),
        "num_operations": str(num_operations),
        "num_passed": str(num_passed),
        "num_failed": str(num_failed),
        "violations": " | ".join(result.violations_found),
    }


def _timestamp_str(timestamp: datetime | None) -> str:
    value = timestamp or datetime.now(UTC)
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
