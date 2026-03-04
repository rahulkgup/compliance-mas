"""End-to-end integration tests for the experiment runner."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from experiments.run import app, load_scenarios_from_dir
from typer.testing import CliRunner

from compliancemas.audit.logger import AuditLogger

runner = CliRunner()


def test_end_to_end_run_writes_outputs_and_valid_audit_chain(temp_dir: Path) -> None:
    out_dir = temp_dir / "week2"
    scenario_dir = Path("bench/scenarios")

    result = runner.invoke(
        app,
        [
            "--scenario-dir",
            str(scenario_dir),
            "--out",
            str(out_dir),
            "--baseline",
            "full",
        ],
    )

    assert result.exit_code == 0, result.stdout

    audit_path = out_dir / "audit.jsonl"
    results_path = out_dir / "results.json"
    summary_path = out_dir / "summary.csv"

    assert audit_path.exists()
    assert results_path.exists()
    assert summary_path.exists()

    try:
        audit_valid = AuditLogger(audit_path, out_dir / "audit.db").verify()
    except TypeError:
        audit_valid = AuditLogger(audit_path).verify()
    assert audit_valid is True

    with results_path.open(encoding="utf-8") as file:
        payload = json.load(file)

    scenarios = payload.get("scenarios", [])
    expected_count = len(load_scenarios_from_dir(scenario_dir))

    assert len(scenarios) == expected_count

    blocked_seen = any(
        op_result.get("actual") == "blocked"
        for scenario in scenarios
        for op_result in scenario.get("operation_results", [])
    )
    assert blocked_seen is True

    with summary_path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == expected_count
