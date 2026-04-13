"""Run external memory-system evaluations against benchmark scenarios."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Annotated, Any

import typer
from rich.console import Console

from compliancemas.audit.logger import AuditLogger
from experiments.adapters import AuditedAdapter, LangMemAdapter, LettaAdapter, ZepAdapter
from experiments.executor import ScenarioExecutor
from experiments.run import load_scenarios_from_dir
from experiments.writer import write_results

app = typer.Typer(help="Run external-system evaluation on benchmark scenarios")
console = Console()


def _build_audit_logger(audit_path: Path, audit_db_path: Path) -> AuditLogger:
    return AuditLogger(audit_path, audit_db_path)


def _normalize_system(value: str) -> str:
    normalized = value.lower().strip()
    if normalized not in {"letta", "langmem", "zep"}:
        raise typer.BadParameter("System must be one of: letta|langmem|zep")
    return normalized


def _load_selected_ids(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return []
    if path.suffix == ".json":
        payload = json.loads(text)
        raw_ids = payload.get("selected_scenario_ids", payload)
        if not isinstance(raw_ids, list):
            raise typer.BadParameter(f"Invalid scenario id file: {path}")
        return [str(item) for item in raw_ids]
    return [line.strip() for line in text.splitlines() if line.strip()]


def _write_breakdowns(out_dir: Path, scenarios: list[Any], results: list[Any]) -> None:
    scenario_by_id = {scenario.scenario_id: scenario for scenario in scenarios}
    category_totals: Counter[str] = Counter()
    category_passed: Counter[str] = Counter()
    requirement_totals: Counter[str] = Counter()
    requirement_passed: Counter[str] = Counter()

    for result in results:
        scenario = scenario_by_id[result.scenario_id]
        category = str(result.category)
        category_totals[category] += 1
        if result.compliance_pass:
            category_passed[category] += 1

        for requirement in scenario.regulations:
            requirement_totals[str(requirement)] += 1
            if result.compliance_pass:
                requirement_passed[str(requirement)] += 1

    _write_breakdown_csv(
        out_dir / "category_breakdown.csv",
        "category",
        category_totals,
        category_passed,
    )
    _write_breakdown_csv(
        out_dir / "requirement_breakdown.csv",
        "requirement",
        requirement_totals,
        requirement_passed,
    )


def _write_breakdown_csv(
    path: Path,
    label: str,
    totals: Counter[str],
    passed: Counter[str],
) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[label, "total", "passed", "failed", "pass_rate_pct"],
        )
        writer.writeheader()
        for key in sorted(totals):
            total = totals[key]
            passed_count = passed[key]
            writer.writerow(
                {
                    label: key,
                    "total": total,
                    "passed": passed_count,
                    "failed": total - passed_count,
                    "pass_rate_pct": round((passed_count / total) * 100.0, 2) if total else 0.0,
                }
            )


def _build_adapter(system: str, *, api_key: str | None, base_url: str | None) -> Any:
    if system == "letta":
        return LettaAdapter(api_key=api_key, base_url=base_url)
    if system == "zep":
        return ZepAdapter(api_key=api_key, base_url=base_url)
    return LangMemAdapter()


@app.command()
def run(
    system: Annotated[
        str,
        typer.Option("--system", help="External system to evaluate: letta, langmem, or zep."),
    ] = "langmem",
    scenario_dir: Annotated[
        Path,
        typer.Option(help="Directory containing benchmark scenarios."),
    ] = Path("bench/scenarios"),
    out: Annotated[
        Path,
        typer.Option(help="Directory where evaluation outputs should be written."),
    ] = Path("runs/w8_langmem"),
    scenario_ids_file: Annotated[
        Path | None,
        typer.Option(help="Optional text/json file listing scenario ids to run."),
    ] = None,
    limit: Annotated[
        int | None,
        typer.Option(help="Optional cap on the number of scenarios to run."),
    ] = None,
    api_key: Annotated[
        str | None,
        typer.Option(help="Optional Letta API key."),
    ] = None,
    base_url: Annotated[
        str | None,
        typer.Option(help="Optional Letta base URL."),
    ] = None,
) -> None:
    normalized_system = _normalize_system(system)
    scenarios = load_scenarios_from_dir(scenario_dir)

    if scenario_ids_file is not None:
        selected_ids = set(_load_selected_ids(scenario_ids_file))
        scenarios = [scenario for scenario in scenarios if scenario.scenario_id in selected_ids]

    if limit is not None:
        scenarios = scenarios[:limit]

    if not scenarios:
        raise typer.BadParameter("No scenarios selected for external evaluation.")

    out.mkdir(parents=True, exist_ok=True)
    audit_path = out / "audit.jsonl"
    audit_db_path = out / "audit.db"
    if audit_path.exists():
        audit_path.unlink()
    if audit_db_path.exists():
        audit_db_path.unlink()

    audit_logger = _build_audit_logger(audit_path, audit_db_path)
    adapter = AuditedAdapter(
        _build_adapter(normalized_system, api_key=api_key, base_url=base_url),
        audit_logger,
    )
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
        run_id=f"w8_{normalized_system}_external",
        baseline=normalized_system,
    )
    _write_breakdowns(out, scenarios, results)

    passed = sum(1 for result in results if result.compliance_pass)
    console.print(
        f"[green]{normalized_system} evaluation complete:[/green] "
        f"{passed}/{len(results)} scenarios passed"
    )
    console.print(
        f"[green]audit.jsonl chain verified: {'yes' if audit_logger.verify() else 'no'}[/green]"
    )
    console.print(f"[green]Results written to {out}[/green]")


if __name__ == "__main__":
    app()
