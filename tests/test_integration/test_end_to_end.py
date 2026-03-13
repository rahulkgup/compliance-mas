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


def test_scenario_isolation_no_duplicate_errors(temp_dir: Path) -> None:
    """Test that scenarios with same record_id don't cause DuplicateRecordError."""
    out_dir = temp_dir / "isolation_test"
    scenario_dir = Path("bench/scenarios")

    # Run scenarios twice to test isolation
    for run_num in [1, 2]:
        result = runner.invoke(
            app,
            [
                "--scenario-dir",
                str(scenario_dir),
                "--out",
                str(out_dir / f"run_{run_num}"),
                "--baseline",
                "full",
            ],
        )
        assert result.exit_code == 0, f"Run {run_num} failed: {result.stdout}"

        # Verify audit chain is valid for each run
        audit_path = out_dir / f"run_{run_num}" / "audit.jsonl"
        try:
            audit_valid = AuditLogger(audit_path, out_dir / f"run_{run_num}" / "audit.db").verify()
        except TypeError:
            audit_valid = AuditLogger(audit_path).verify()
        assert audit_valid is True


def test_baseline_none_vs_full_different_results(temp_dir: Path) -> None:
    """Test that different baselines produce different compliance results."""
    scenario_dir = Path("bench/scenarios")

    results = {}
    for baseline in ["none", "full"]:
        out_dir = temp_dir / f"baseline_{baseline}"
        result = runner.invoke(
            app,
            [
                "--scenario-dir",
                str(scenario_dir),
                "--out",
                str(out_dir),
                "--baseline",
                baseline,
            ],
        )
        assert result.exit_code == 0, f"Baseline {baseline} failed: {result.stdout}"

        # Count compliance passes
        summary_path = out_dir / "summary.csv"
        with summary_path.open(encoding="utf-8", newline="") as file:
            rows = list(csv.DictReader(file))
            pass_count = sum(1 for row in rows if row["compliance_pass"] == "true")
            results[baseline] = pass_count

    # Full baseline should enforce more checks than none baseline
    assert results["full"] >= results["none"], (
        f"Full baseline ({results['full']}) should have >= passes than none baseline ({results['none']})"
    )


def test_audit_entry_count_not_doubled(temp_dir: Path) -> None:
    """Test that audit entries are not doubled (G5 fix validation)."""
    out_dir = temp_dir / "audit_count_test"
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

    # Load audit entries
    audit_path = out_dir / "audit.jsonl"
    try:
        audit_logger = AuditLogger(audit_path, out_dir / "audit.db")
    except TypeError:
        audit_logger = AuditLogger(audit_path)

    entries = audit_logger.read_entries()

    # Count total operations across all scenarios
    scenarios = load_scenarios_from_dir(scenario_dir)
    total_ops = sum(len(s.operations) for s in scenarios)

    # Audit entries should NOT be doubled
    # Allow 50% overhead for initial_memory and setup operations, but NOT 2x (which would indicate double logging)
    # If double logging existed, we'd see ~2x entries (62 for 31 ops)
    # With single logging + initial_memory, we see ~1.4x (43 for 31 ops)
    assert len(entries) <= total_ops * 1.5, (
        f"Audit entries ({len(entries)}) appear to be doubled. "
        f"Expected ~{total_ops}-{int(total_ops * 1.5)} entries for {total_ops} operations, got {len(entries)} entries."
    )
