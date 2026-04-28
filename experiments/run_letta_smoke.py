"""Run a small stratified ComplianceMAS smoke test against Letta."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from bench.loader import load_scenario
from rich.console import Console

from compliancemas.audit.logger import AuditLogger
from experiments.adapters import AuditedAdapter, LettaAdapter
from experiments.executor import ScenarioExecutor
from experiments.writer import write_results

SMOKE_SCENARIO_IDS = (
    "s001",
    "s034",
    "s002",
    "s084",
    "s003",
    "s042",
    "s009",
    "s011",
    "s048",
    "s049",
)

app = typer.Typer(help="Run a 10-scenario Letta smoke test")
console = Console()


def _build_audit_logger(audit_path: Path, audit_db_path: Path) -> AuditLogger:
    """Construct the audit logger for smoke runs."""
    return AuditLogger(audit_path, audit_db_path)


def _resolve_smoke_paths(scenario_dir: Path) -> list[Path]:
    paths: list[Path] = []
    for scenario_id in SMOKE_SCENARIO_IDS:
        matches = sorted(scenario_dir.rglob(f"{scenario_id}_*.json"))
        if len(matches) != 1:
            raise typer.BadParameter(
                f"Expected exactly one scenario file for {scenario_id}, found {len(matches)}"
            )
        paths.append(matches[0])
    return paths


@app.command()
def run(
    scenario_dir: Annotated[
        Path,
        typer.Option(help="Directory containing benchmark scenarios."),
    ] = Path("bench/scenarios"),
    out: Annotated[
        Path,
        typer.Option(help="Directory where smoke-test outputs should be written."),
    ] = Path("runs/letta_smoke"),
    api_key: Annotated[
        str | None,
        typer.Option(help="Optional Letta API key. Defaults to LETTA_API_KEY."),
    ] = None,
    base_url: Annotated[
        str | None,
        typer.Option(help="Optional Letta base URL for self-hosted deployments."),
    ] = None,
) -> None:
    """Run a 10-scenario stratified smoke test against Letta."""
    scenario_paths = _resolve_smoke_paths(scenario_dir)
    scenarios = [load_scenario(path) for path in scenario_paths]

    out.mkdir(parents=True, exist_ok=True)
    audit_path = out / "audit.jsonl"
    audit_db_path = out / "audit.db"
    if audit_path.exists():
        audit_path.unlink()
    if audit_db_path.exists():
        audit_db_path.unlink()

    audit_logger = _build_audit_logger(audit_path, audit_db_path)
    adapter = AuditedAdapter(LettaAdapter(api_key=api_key, base_url=base_url), audit_logger)
    executor = ScenarioExecutor(adapter, audit_logger)

    results = []
    try:
        for scenario in scenarios:
            console.print(f"Running {scenario.scenario_id}: {scenario.name}")
            results.append(executor.execute(scenario))
    finally:
        adapter.close()

    write_results(
        out,
        results,
        run_id="w7_letta_smoke",
        baseline="letta",
    )

    passed = sum(1 for result in results if result.compliance_pass)
    console.print(
        f"[green]Letta smoke test complete:[/green] {passed}/{len(results)} scenarios passed"
    )
    console.print(
        f"[green]audit.jsonl chain verified: {'yes' if audit_logger.verify() else 'no'}[/green]"
    )
    console.print(f"[green]Results written to {out}[/green]")


if __name__ == "__main__":
    app()
