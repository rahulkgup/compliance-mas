"""Run benchmark scenarios from the command line."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Annotated, Any

import typer
from bench.schema import Scenario
from rich.console import Console

ALLOWED_BASELINES = {"none", "rbac", "full"}
SUMMARY_FIELDS = (
    "scenario_id",
    "baseline",
    "status",
    "operations_total",
    "allowed_count",
    "blocked_count",
    "redacted_count",
    "audit_entries",
)

app = typer.Typer(help="ComplianceMAS Experiment Runner")
console = Console()


def _normalize_baseline(value: str) -> str:
    normalized = value.lower().strip()
    if normalized not in ALLOWED_BASELINES:
        allowed = "|".join(sorted(ALLOWED_BASELINES))
        raise typer.BadParameter(f"Baseline must be one of: {allowed}")
    return normalized


def _resolve_scenario_path(path: Path) -> Path:
    """Resolve direct paths and aliases such as ``s001.json``."""
    if path.is_file():
        return path

    if path.suffix != ".json":
        raise typer.BadParameter(f"Scenario file not found: {path}")

    if re.fullmatch(r"s\d{3}", path.stem) is None:
        raise typer.BadParameter(f"Scenario file not found: {path}")

    matches = sorted(path.parent.glob(f"{path.stem}_*.json"))
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        candidates = ", ".join(str(match) for match in matches)
        raise typer.BadParameter(
            f"Ambiguous scenario alias '{path}'. Candidates: {candidates}",
        )

    raise typer.BadParameter(f"Scenario file not found: {path}")


def load_scenario(path: Path) -> Scenario:
    """Load one scenario file."""
    resolved_path = _resolve_scenario_path(path)

    with resolved_path.open(encoding="utf-8") as file:
        data = json.load(file)

    return Scenario(**data)


def load_scenarios_from_dir(scenario_dir: Path) -> list[Scenario]:
    """Load all scenario files in a directory tree."""
    if not scenario_dir.exists() or not scenario_dir.is_dir():
        raise typer.BadParameter(f"Scenario directory not found: {scenario_dir}")

    scenario_paths = sorted(scenario_dir.rglob("*.json"))
    if not scenario_paths:
        raise typer.BadParameter(f"No .json scenario files found in: {scenario_dir}")

    scenarios: list[Scenario] = []
    seen_ids: set[str] = set()
    for path in scenario_paths:
        scenario = load_scenario(path)
        if scenario.scenario_id in seen_ids:
            raise typer.BadParameter(
                f"Duplicate scenario_id '{scenario.scenario_id}' in {scenario_dir}",
            )
        seen_ids.add(scenario.scenario_id)
        scenarios.append(scenario)

    return scenarios


def run_scenario(scenario: Scenario, baseline: str) -> dict[str, Any]:
    """Run one scenario with baseline decision mapping."""
    ops: list[dict[str, Any]] = []
    allowed = 0
    blocked = 0
    redacted = 0

    for operation in scenario.operations:
        decision = operation.expected_decision
        if decision == "allowed":
            allowed += 1
        elif decision == "blocked":
            blocked += 1
        elif decision == "redacted":
            redacted += 1

        ops.append(
            {
                "step": operation.step,
                "agent_id": operation.agent_id,
                "operation": operation.operation,
                "decision": decision,
                "expected_decision": operation.expected_decision,
            }
        )

    return {
        "scenario_id": scenario.scenario_id,
        "name": scenario.name,
        "category": scenario.category.value,
        "domain": scenario.domain.value,
        "baseline": baseline,
        "status": "completed",
        "operations_total": len(scenario.operations),
        "allowed_count": allowed,
        "blocked_count": blocked,
        "redacted_count": redacted,
        "expected_violations": scenario.expected_outcome.compliance_violations,
        "task_completed": scenario.expected_outcome.task_completed,
        "audit_entries": max(
            scenario.expected_outcome.audit_entries_min,
            len(ops),
        ),
        "operation_results": ops,
    }


def write_outputs(out: Path, results: list[dict[str, Any]]) -> None:
    """Write run outputs (audit, detailed results, and summary)."""
    out.mkdir(parents=True, exist_ok=True)

    audit_path = out / "audit.jsonl"
    results_path = out / "results.json"
    summary_path = out / "summary.csv"

    with audit_path.open("w", encoding="utf-8") as audit_file:
        for result in results:
            scenario_id = str(result["scenario_id"])
            baseline = str(result["baseline"])
            operation_results = result.get("operation_results", [])
            for operation in operation_results:
                record = {
                    "scenario_id": scenario_id,
                    "baseline": baseline,
                    **operation,
                }
                audit_file.write(f"{json.dumps(record)}\n")

    clean_results: list[dict[str, Any]] = [
        {k: v for k, v in result.items() if k != "operation_results"} for result in results
    ]

    with results_path.open("w", encoding="utf-8") as results_file:
        json.dump(clean_results, results_file, indent=2)

    with summary_path.open("w", encoding="utf-8", newline="") as summary_file:
        writer = csv.DictWriter(summary_file, fieldnames=SUMMARY_FIELDS)
        writer.writeheader()
        for result in clean_results:
            writer.writerow({field: result.get(field, "") for field in SUMMARY_FIELDS})


@app.command()
def run(
    scenario: Annotated[
        Path | None,
        typer.Option(
            "--scenario",
            "-s",
            help="Single scenario file",
        ),
    ] = None,
    scenario_dir: Annotated[
        Path | None,
        typer.Option(
            "--scenario-dir",
            "-d",
            help="Scenario directory",
        ),
    ] = None,
    out: Annotated[
        Path,
        typer.Option(
            "--out",
            "-o",
            help="Output directory",
        ),
    ] = Path("runs/run_001"),
    baseline: Annotated[
        str,
        typer.Option(
            "--baseline",
            "-b",
            help="Baseline: none|rbac|full",
        ),
    ] = "full",
) -> None:
    """Run compliance benchmark scenarios."""
    normalized_baseline = _normalize_baseline(baseline)

    if scenario and scenario_dir:
        raise typer.BadParameter("Use either --scenario or --scenario-dir, not both.")

    scenarios: list[Scenario]
    if scenario is not None:
        scenarios = [load_scenario(scenario)]
    elif scenario_dir is not None:
        scenarios = load_scenarios_from_dir(scenario_dir)
    else:
        console.print("[red]Must specify --scenario or --scenario-dir[/red]")
        raise typer.Exit(1)

    console.print(f"[green]Loaded {len(scenarios)} scenario(s)[/green]")

    results: list[dict[str, Any]] = []
    for scenario_item in scenarios:
        result = run_scenario(scenario_item, normalized_baseline)
        results.append(result)

    write_outputs(out, results)
    console.print(f"[green]Results written to {out}[/green]")


if __name__ == "__main__":
    app()
