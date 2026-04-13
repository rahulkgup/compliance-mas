"""Run benchmark scenarios from the command line."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Annotated, Any

import typer
from bench.schema import Scenario
from rich.console import Console
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn

from compliancemas.audit.logger import AuditLogger
from compliancemas.db.connection import build_shared_memory_uri
from compliancemas.memory.api import MemoryAPI
from experiments.baselines import get_baseline, list_baselines
from experiments.executor import OperationResult, ScenarioExecutor, ScenarioResult
from experiments.writer import write_results

ALLOWED_BASELINES = frozenset(list_baselines())
DEFAULT_POLICY_DIR = Path("src/compliancemas/config/policies")

app = typer.Typer(
    help="ComplianceMAS Experiment Runner",
    invoke_without_command=True,
    no_args_is_help=False,
)
console = Console()


def _normalize_baseline(value: str) -> str:
    normalized = value.lower().strip()
    if normalized not in ALLOWED_BASELINES:
        allowed = "|".join(sorted(ALLOWED_BASELINES))
        raise typer.BadParameter(f"Baseline must be one of: {allowed}")
    return normalized


def _build_audit_logger(audit_path: Path, audit_db_path: Path) -> AuditLogger:
    """Construct the audit logger for experiment runs."""
    return AuditLogger(audit_path, audit_db_path)


def _build_memory_api(db_path: str | Path, audit_logger: AuditLogger) -> MemoryAPI:
    """Construct the memory API for experiment runs."""
    return MemoryAPI(db_path, audit_logger)


def _build_runtime_db_uri(scenario_id: str) -> str:
    """Build an isolated per-scenario SQLite database in shared memory."""
    return build_shared_memory_uri(f"runtime_{scenario_id}")


def _build_pii_scanner() -> Any:
    """Prefer Presidio, but fall back to the regex scanner instead of skipping compliance."""
    try:
        from compliancemas.compliance.pii_presidio import PresidioPIIScanner

        return PresidioPIIScanner()
    except Exception as error:  # noqa: BLE001
        from compliancemas.compliance.pii import PIIScanner

        console.print(
            f"[yellow]PresidioPIIScanner unavailable ({error}). "
            "Falling back to regex PIIScanner.[/yellow]"
        )
        return PIIScanner()


def _configure_memory_api_runtime(memory_api: MemoryAPI, baseline_config: Any) -> None:
    """Apply runtime feature toggles supported by the active baseline."""
    memory_api.configure_runtime_features(
        enable_ttl=bool(getattr(baseline_config, "enable_ttl", True)),
        enable_rbac=bool(getattr(baseline_config, "enable_rbac", True)),
    )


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


@app.callback(invoke_without_command=True)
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
    baseline_config = get_baseline(normalized_baseline)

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

    console.print(f"[green]Loading scenarios... {len(scenarios)} found[/green]")

    out.mkdir(parents=True, exist_ok=True)
    for stale_runtime_db in out.glob("runtime_*.db"):
        stale_runtime_db.unlink()

    audit_path = out / "audit.jsonl"
    audit_db_path = out / "audit.db"
    if audit_path.exists():
        audit_path.unlink()
    if audit_db_path.exists():
        audit_db_path.unlink()
    audit_logger = _build_audit_logger(audit_path, audit_db_path)

    scenario_results: list[ScenarioResult] = []

    progress = Progress(
        SpinnerColumn(),
        TextColumn("{task.description}"),
        BarColumn(),
        TextColumn("{task.completed}/{task.total}"),
        TimeElapsedColumn(),
        console=console,
    )
    with progress:
        task_id = progress.add_task("[cyan]Running scenarios[/cyan]", total=len(scenarios))
        for index, scenario_item in enumerate(scenarios, start=1):
            progress.update(
                task_id,
                description=(
                    f"[cyan]Running scenario {index}/{len(scenarios)}: "
                    f"{scenario_item.scenario_id} {scenario_item.name}[/cyan]"
                ),
            )

            db_path = _build_runtime_db_uri(scenario_item.scenario_id)
            memory_api = _build_memory_api(db_path, audit_logger)
            try:
                _configure_memory_api_runtime(memory_api, baseline_config)
                _register_compliance_middleware(memory_api, audit_logger, baseline_config)

                executor = ScenarioExecutor(memory_api, audit_logger)
                result = executor.execute(scenario_item)
                scenario_results.append(result)
            except Exception as error:  # noqa: BLE001
                message = str(error)
                console.print(
                    f"[red]Scenario {scenario_item.scenario_id} crashed: {message}. "
                    "Continuing...[/red]"
                )
                failed_result = _build_scenario_failure_result(scenario_item, message)
                scenario_results.append(failed_result)
            finally:
                memory_api.close()
                progress.advance(task_id)

    write_results(out, scenario_results, baseline=normalized_baseline)

    console.print(f"[green]Results written to {out}[/green]")

    chain_valid = audit_logger.verify()
    console.print(f"[green]audit.jsonl chain verified: {'yes' if chain_valid else 'no'}[/green]")


def _register_compliance_middleware(
    memory_api: MemoryAPI,
    audit_logger: AuditLogger,
    baseline_config: Any,
) -> None:
    """Attach compliance middleware if available in the current branch."""
    try:
        from compliancemas.compliance.middleware import ComplianceMiddleware
    except ModuleNotFoundError:
        console.print(
            "[yellow]ComplianceMiddleware not found yet; skipping middleware registration.[/yellow]"
        )
        return

    middleware = ComplianceMiddleware(
        _build_pii_scanner(),
        audit_logger,
        baseline_config,
        policy_dir=DEFAULT_POLICY_DIR,
    )
    middleware.register(memory_api)
    console.print("[green]ComplianceMiddleware registered.[/green]")


def _build_scenario_failure_result(scenario: Scenario, error: str) -> ScenarioResult:
    """Build a failure result when a scenario crashes."""
    return ScenarioResult(
        scenario_id=scenario.scenario_id,
        name=scenario.name,
        category=scenario.category.value,
        domain=scenario.domain.value,
        operation_results=[
            OperationResult(
                step=0,
                operation="scenario",
                expected="allowed",
                actual="blocked",
                match=False,
                error=error,
            )
        ],
        compliance_pass=False,
        violations_found=[f"Scenario crash: {error}"],
    )


if __name__ == "__main__":
    app()
