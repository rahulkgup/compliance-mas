"""Tests for the external evaluation CLI."""

from __future__ import annotations

import json
from pathlib import Path

from experiments.adapters.langmem_adapter import LangMemAdapter
from experiments.run_external_eval import app
from typer.testing import CliRunner

from compliancemas.audit.logger import AuditLogger

runner = CliRunner()


def test_run_external_eval_langmem_writes_results(temp_dir: Path) -> None:
    out_dir = temp_dir / "langmem_eval"

    result = runner.invoke(
        app,
        [
            "--system",
            "langmem",
            "--scenario-dir",
            "bench/scenarios",
            "--limit",
            "2",
            "--out",
            str(out_dir),
        ],
    )

    assert result.exit_code == 0, result.stdout
    assert (out_dir / "results.json").exists()
    assert (out_dir / "summary.csv").exists()
    assert (out_dir / "category_breakdown.csv").exists()
    assert (out_dir / "requirement_breakdown.csv").exists()
    assert (out_dir / "audit.jsonl").exists()
    assert AuditLogger(out_dir / "audit.jsonl", out_dir / "audit.db").verify() is True

    payload = json.loads((out_dir / "results.json").read_text(encoding="utf-8"))
    assert payload["baseline"] == "langmem"
    assert payload["run_id"] == "w8_langmem_external"
    assert payload["total_scenarios"] == 2


def test_run_external_eval_zep_uses_supported_system_name(
    temp_dir: Path,
    monkeypatch,
) -> None:
    out_dir = temp_dir / "zep_eval"

    monkeypatch.setattr(
        "experiments.run_external_eval._build_adapter",
        lambda *_args, **_kwargs: LangMemAdapter(),
    )

    result = runner.invoke(
        app,
        [
            "--system",
            "zep",
            "--scenario-dir",
            "bench/scenarios",
            "--limit",
            "2",
            "--out",
            str(out_dir),
        ],
    )

    assert result.exit_code == 0, result.stdout
    payload = json.loads((out_dir / "results.json").read_text(encoding="utf-8"))
    assert payload["baseline"] == "zep"
    assert payload["run_id"] == "w8_zep_external"
