"""Tests for experiment runner CLI."""

from __future__ import annotations

import json
from pathlib import Path

from experiments.run import app, load_scenario, run_scenario
from typer.testing import CliRunner

runner = CliRunner()


def test_run_single_scenario_creates_outputs(temp_dir: Path) -> None:
    scenario_path = Path("bench/scenarios/healthcare/s006_pii_blocked_store.json")
    out_dir = temp_dir / "run_output"

    result = runner.invoke(
        app,
        [
            "--scenario",
            str(scenario_path),
            "--out",
            str(out_dir),
            "--baseline",
            "full",
        ],
    )

    assert result.exit_code == 0, result.stdout
    assert (out_dir / "audit.jsonl").exists()
    assert (out_dir / "results.json").exists()
    assert (out_dir / "summary.csv").exists()

    payload = json.loads((out_dir / "results.json").read_text(encoding="utf-8"))
    assert isinstance(payload, dict)
    assert payload["scenarios"]
    assert payload["scenarios"][0]["scenario_id"] == "s006"


def test_run_single_scenario_alias_path_resolves(temp_dir: Path) -> None:
    out_dir = temp_dir / "alias_run_output"

    result = runner.invoke(
        app,
        [
            "--scenario",
            "bench/scenarios/healthcare/s006.json",
            "--out",
            str(out_dir),
            "--baseline",
            "full",
        ],
    )

    assert result.exit_code == 0, result.stdout
    payload = json.loads((out_dir / "results.json").read_text(encoding="utf-8"))
    assert payload["scenarios"][0]["scenario_id"] == "s006"


def test_run_requires_scenario_argument(temp_dir: Path) -> None:
    out_dir = temp_dir / "missing_input"
    result = runner.invoke(app, ["--out", str(out_dir)])

    assert result.exit_code == 1
    assert "Must specify --scenario or --scenario-dir" in result.stdout


def test_run_scenario_uses_db_for_pii_blocking() -> None:
    scenario = load_scenario(Path("bench/scenarios/healthcare/s006_pii_blocked_store.json"))

    result = run_scenario(scenario, "full")
    decisions = [item["decision"] for item in result["operation_results"]]

    assert decisions == ["allowed", "blocked"]


def test_run_scenario_uses_db_for_rbac_and_delete_flow() -> None:
    rbac_scenario = load_scenario(
        Path("bench/scenarios/financial/s007_rbac_role_hierarchy.json"),
    )
    delete_scenario = load_scenario(
        Path("bench/scenarios/hr/s009_delete_propagation.json"),
    )

    rbac_result = run_scenario(rbac_scenario, "full")
    delete_result = run_scenario(delete_scenario, "full")

    rbac_decisions = [item["decision"] for item in rbac_result["operation_results"]]
    delete_decisions = [item["decision"] for item in delete_result["operation_results"]]

    assert rbac_decisions == ["allowed", "allowed", "blocked"]
    assert delete_decisions == ["allowed", "allowed", "allowed", "blocked"]


def test_run_scenario_enforces_ttl_only_in_full_baseline() -> None:
    scenario = load_scenario(Path("bench/scenarios/legal/s008_ttl_read_expired.json"))

    full_result = run_scenario(scenario, "full")
    none_result = run_scenario(scenario, "none")

    full_decisions = [item["decision"] for item in full_result["operation_results"]]
    none_decisions = [item["decision"] for item in none_result["operation_results"]]

    assert full_decisions == ["allowed", "blocked"]
    assert none_decisions == ["allowed", "allowed"]
