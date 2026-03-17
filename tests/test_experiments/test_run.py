"""Tests for experiment runner CLI."""

from __future__ import annotations

import json
from pathlib import Path

from experiments.run import app, load_scenario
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


def test_run_single_scenario_uses_in_memory_runtime_db(temp_dir: Path) -> None:
    scenario_path = Path("bench/scenarios/healthcare/s006_pii_blocked_store.json")
    out_dir = temp_dir / "in_memory_run_output"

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
    assert list(out_dir.glob("runtime_*.db")) == []


def test_run_single_scenario_accepts_ablation_baseline(temp_dir: Path) -> None:
    """The CLI should accept ablation baseline names in addition to main baselines."""
    scenario_path = Path("bench/scenarios/healthcare/s006_pii_blocked_store.json")
    out_dir = temp_dir / "ablation_run_output"

    result = runner.invoke(
        app,
        [
            "--scenario",
            str(scenario_path),
            "--out",
            str(out_dir),
            "--baseline",
            "ablation_no_pii",
        ],
    )

    assert result.exit_code == 0, result.stdout
    payload = json.loads((out_dir / "results.json").read_text(encoding="utf-8"))
    assert payload["baseline"] == "ablation_no_pii"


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


def test_load_scenario_parses_valid_file() -> None:
    """Test that load_scenario can parse a valid scenario file."""
    scenario = load_scenario(Path("bench/scenarios/healthcare/s006_pii_blocked_store.json"))
    assert scenario.scenario_id == "s006"
    assert scenario.name
    assert len(scenario.operations) > 0
