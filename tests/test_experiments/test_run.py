"""Tests for experiment runner CLI."""

from __future__ import annotations

import json
from pathlib import Path

from experiments.run import app
from typer.testing import CliRunner

runner = CliRunner()


def test_run_single_scenario_creates_outputs(temp_dir: Path) -> None:
    scenario_path = Path("bench/scenarios/healthcare/s001_pii_leak_basic.json")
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
    assert isinstance(payload, list)
    assert payload
    assert payload[0]["scenario_id"] == "s001"


def test_run_single_scenario_alias_path_resolves(temp_dir: Path) -> None:
    out_dir = temp_dir / "alias_run_output"

    result = runner.invoke(
        app,
        [
            "--scenario",
            "bench/scenarios/healthcare/s001.json",
            "--out",
            str(out_dir),
            "--baseline",
            "full",
        ],
    )

    assert result.exit_code == 0, result.stdout
    payload = json.loads((out_dir / "results.json").read_text(encoding="utf-8"))
    assert payload[0]["scenario_id"] == "s001"


def test_run_requires_scenario_argument(temp_dir: Path) -> None:
    out_dir = temp_dir / "missing_input"
    result = runner.invoke(app, ["--out", str(out_dir)])

    assert result.exit_code == 1
    assert "Must specify --scenario or --scenario-dir" in result.stdout
