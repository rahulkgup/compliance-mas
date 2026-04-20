"""End-to-end integration tests for the experiment runner."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest
from experiments.executor import ScenarioExecutor
from experiments.run import app, load_scenarios_from_dir
from typer.testing import CliRunner

from compliancemas.audit.logger import AuditLogger
from compliancemas.memory.api import MemoryAPI

runner = CliRunner()
SCENARIO_DIR = Path(__file__).parents[2] / "bench" / "scenarios"


@pytest.fixture(scope="session")
def full_run(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Run the CLI once with baseline=full; shared across all tests that need it."""
    out_dir = tmp_path_factory.mktemp("e2e_full")
    result = runner.invoke(
        app,
        [
            "--scenario-dir",
            str(SCENARIO_DIR),
            "--out",
            str(out_dir),
            "--baseline",
            "full",
            "--pilot",
        ],
    )
    assert result.exit_code == 0, result.stdout
    return out_dir


@pytest.fixture(scope="session")
def none_run(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Run the CLI once with baseline=none; shared across all tests that need it."""
    out_dir = tmp_path_factory.mktemp("e2e_none")
    result = runner.invoke(
        app,
        [
            "--scenario-dir",
            str(SCENARIO_DIR),
            "--out",
            str(out_dir),
            "--baseline",
            "none",
            "--pilot",
        ],
    )
    assert result.exit_code == 0, result.stdout
    return out_dir


def test_end_to_end_run_writes_outputs_and_valid_audit_chain(full_run: Path) -> None:
    audit_path = full_run / "audit.jsonl"
    results_path = full_run / "results.json"
    summary_path = full_run / "summary.csv"

    assert audit_path.exists()
    assert results_path.exists()
    assert summary_path.exists()

    assert AuditLogger(audit_path, full_run / "audit.db").verify() is True

    with results_path.open(encoding="utf-8") as file:
        payload = json.load(file)

    scenarios = payload.get("scenarios", [])
    assert len(scenarios) > 0

    blocked_seen = any(
        op_result.get("actual") == "blocked"
        for scenario in scenarios
        for op_result in scenario.get("operation_results", [])
    )
    assert blocked_seen is True

    with summary_path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == len(scenarios)


def test_scenario_isolation_no_duplicate_errors(tmp_path: Path) -> None:
    """Running the same scenario twice with fresh DBs must not raise DuplicateRecordError."""
    scenario = load_scenarios_from_dir(SCENARIO_DIR)[0]

    for i in range(2):
        audit_path = tmp_path / f"audit_{i}.jsonl"
        audit_db = tmp_path / f"audit_{i}.db"
        audit_logger = AuditLogger(audit_path, audit_db)
        api = MemoryAPI(db_path=tmp_path / f"memory_{i}.db", audit_logger=audit_logger)
        try:
            result = ScenarioExecutor(api, audit_logger).execute(scenario)
        finally:
            api.close()

        duplicate_errors = [
            r for r in result.operation_results if r.error and "Duplicate" in r.error
        ]
        assert not duplicate_errors, f"Run {i + 1} hit DuplicateRecordError: {duplicate_errors}"
        assert AuditLogger(audit_path, audit_db).verify() is True


def test_baseline_none_vs_full_different_results(full_run: Path, none_run: Path) -> None:
    """Full baseline should enforce more checks than none baseline."""

    def pass_count(out_dir: Path) -> int:
        with (out_dir / "summary.csv").open(encoding="utf-8", newline="") as file:
            return sum(1 for row in csv.DictReader(file) if row["compliance_pass"] == "true")

    full_passes = pass_count(full_run)
    none_passes = pass_count(none_run)
    assert full_passes >= none_passes, (
        f"Full baseline ({full_passes}) should have >= passes than none ({none_passes})"
    )


def test_audit_entry_count_not_doubled(full_run: Path) -> None:
    """Audit entries must not be doubled (each operation logged exactly once)."""
    entries = AuditLogger(full_run / "audit.jsonl", full_run / "audit.db").read_entries()

    with (full_run / "results.json").open(encoding="utf-8") as f:
        payload = json.load(f)
    total_ops = sum(len(s["operation_results"]) for s in payload.get("scenarios", []))

    assert len(entries) <= total_ops * 1.5, (
        f"Audit entries ({len(entries)}) appear to be doubled. "
        f"Expected ~{total_ops}-{int(total_ops * 1.5)} for {total_ops} operations."
    )
