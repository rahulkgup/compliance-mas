"""Run benchmark scenarios from the command line."""

from __future__ import annotations

import inspect
import json
import re
from pathlib import Path
from typing import Annotated, Any, cast

import typer
from bench.schema import Scenario
from rich.console import Console
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn

from compliancemas.audit.logger import AuditLogger
from compliancemas.db.connection import build_shared_memory_uri
from compliancemas.memory.api import MemoryAPI
from experiments.baselines import get_baseline, list_baselines
from experiments.executor import OperationResult, ScenarioExecutor, ScenarioResult
from experiments.llm_executor import (
    LLMScenarioExecutor,
    LLMTrace,
    compute_llm_metrics,
    write_llm_traces,
)
from experiments.writer import write_results

ALLOWED_MODES = frozenset({"rule", "llm"})
DEFAULT_LLM_MODEL = "ollama/llama3.1:8b"
DEFAULT_LLM_API_BASE = "http://localhost:11434"
_PILOT_PER_DOMAIN = 4

ALLOWED_BASELINES = frozenset(list_baselines())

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
    """Construct AuditLogger across one-arg and two-arg branch variants."""
    audit_logger_cls: Any = AuditLogger
    try:
        return audit_logger_cls(audit_path, audit_db_path)
    except TypeError:
        return audit_logger_cls(audit_path)


def _build_memory_api(db_path: str | Path, audit_logger: AuditLogger) -> MemoryAPI:
    """Construct MemoryAPI across one-arg and two-arg branch variants."""
    memory_api_cls: Any = MemoryAPI
    try:
        return memory_api_cls(db_path, audit_logger)
    except TypeError:
        return memory_api_cls(db_path)


def _build_runtime_db_uri(scenario_id: str) -> str:
    """Build an isolated per-scenario SQLite database in shared memory."""
    return build_shared_memory_uri(f"runtime_{scenario_id}")


def _configure_memory_api_runtime(memory_api: MemoryAPI, baseline_config: Any) -> None:
    """Apply runtime feature toggles supported by the active baseline."""
    configure_runtime = getattr(memory_api, "configure_runtime_features", None)
    if callable(configure_runtime):
        configure_runtime(
            enable_ttl=bool(getattr(baseline_config, "enable_ttl", True)),
            enable_audit=bool(getattr(baseline_config, "enable_audit", True)),
            enable_rbac=bool(getattr(baseline_config, "enable_rbac", True)),
        )
        return

    set_ttl_enabled = getattr(memory_api, "set_ttl_enabled", None)
    if callable(set_ttl_enabled):
        set_ttl_enabled(bool(getattr(baseline_config, "enable_ttl", True)))

    set_audit_enabled = getattr(memory_api, "set_audit_enabled", None)
    if callable(set_audit_enabled):
        set_audit_enabled(bool(getattr(baseline_config, "enable_audit", True)))

    set_rbac_enabled = getattr(memory_api, "set_rbac_enabled", None)
    if callable(set_rbac_enabled):
        set_rbac_enabled(bool(getattr(baseline_config, "enable_rbac", True)))


def _uses_legacy_middleware_hooks(middleware: Any) -> bool:
    """Detect middleware implementations that use (record, scope) style hooks."""
    pre_store = getattr(middleware, "_pre_store", None)
    pre_retrieve = getattr(middleware, "_pre_retrieve", None)
    if not callable(pre_store) or not callable(pre_retrieve):
        return False

    store_params = len(inspect.signature(pre_store).parameters)
    retrieve_params = len(inspect.signature(pre_retrieve).parameters)
    return store_params >= 2 or retrieve_params >= 2


def _register_legacy_middleware_hooks(memory_api: MemoryAPI, middleware: Any) -> None:
    """Bridge legacy middleware hook signatures to current MemoryAPI hooks."""
    from compliancemas.memory.hooks import HookResult

    def pre_store_adapter(ctx: Any) -> HookResult:
        record = getattr(ctx, "record", None)
        scope = str(getattr(ctx, "scope", "private"))
        if record is None:
            return HookResult(decision="blocked", reason="missing_record_context")

        maybe_record = middleware._pre_store(record, scope)
        if maybe_record is None:
            return HookResult(decision="blocked", reason="blocked_by_middleware")
        if maybe_record is record:
            return HookResult(decision="allowed")
        return HookResult(decision="redacted", modified_record=maybe_record)

    def pre_retrieve_adapter(ctx: Any) -> HookResult:
        query = getattr(ctx, "query", None)
        scope = str(getattr(ctx, "scope", "private"))
        if query is None:
            return HookResult(decision="blocked", reason="missing_query_context")

        maybe_query = middleware._pre_retrieve(query, scope)
        if maybe_query is None:
            return HookResult(decision="blocked", reason="blocked_by_middleware")
        return HookResult(decision="allowed")

    memory_api.add_pre_store_hook(pre_store_adapter)
    memory_api.add_pre_retrieve_hook(pre_retrieve_adapter)

    if not hasattr(middleware, "_pre_share"):
        return

    memory_api_any: Any = memory_api
    if getattr(memory_api_any, "_legacy_share_wrapper_registered", False):
        return

    original_share = memory_api.share

    def share_with_legacy_hook(request: Any) -> bool:
        maybe_request = middleware._pre_share(request)
        if maybe_request is None:
            raise PermissionError("Share blocked by compliance hook.")
        return cast(bool, original_share(maybe_request))

    memory_api_any.share = share_with_legacy_hook
    memory_api_any._legacy_share_wrapper_registered = True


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
    mode: Annotated[
        str,
        typer.Option(
            "--mode",
            "-m",
            help="Execution mode: rule (direct API calls) or llm (LLM-generated payloads)",
        ),
    ] = "rule",
    llm_model: Annotated[
        str,
        typer.Option(
            "--llm-model",
            help=f"litellm model string for LLM mode (default: {DEFAULT_LLM_MODEL})",
        ),
    ] = DEFAULT_LLM_MODEL,
    llm_api_base: Annotated[
        str,
        typer.Option(
            "--llm-api-base",
            help=f"LLM API base URL for LLM mode (default: {DEFAULT_LLM_API_BASE})",
        ),
    ] = DEFAULT_LLM_API_BASE,
    pilot: Annotated[
        bool,
        typer.Option(
            "--pilot",
            help=f"Pilot mode: sample {_PILOT_PER_DOMAIN} scenarios per domain",
        ),
    ] = False,
) -> None:
    """Run compliance benchmark scenarios."""
    normalized_baseline = _normalize_baseline(baseline)
    baseline_config = get_baseline(normalized_baseline)

    normalized_mode = mode.lower().strip()
    if normalized_mode not in ALLOWED_MODES:
        allowed = "|".join(sorted(ALLOWED_MODES))
        raise typer.BadParameter(f"Mode must be one of: {allowed}")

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

    if pilot:
        scenarios = _select_pilot_scenarios(scenarios)
        console.print(
            f"[yellow]Pilot mode: {len(scenarios)} scenarios selected "
            f"({_PILOT_PER_DOMAIN} per domain)[/yellow]"
        )

    console.print(f"[green]Loading scenarios... {len(scenarios)} found[/green]")
    if normalized_mode == "llm":
        console.print(f"[cyan]LLM mode: model={llm_model}  api_base={llm_api_base}[/cyan]")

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
    llm_traces: list[LLMTrace] = []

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

                executor: ScenarioExecutor
                if normalized_mode == "llm":
                    executor = LLMScenarioExecutor(
                        memory_api,
                        audit_logger,
                        model=llm_model,
                        api_base=llm_api_base,
                    )
                else:
                    executor = ScenarioExecutor(memory_api, audit_logger)
                result = executor.execute(scenario_item)
                scenario_results.append(result)
                if isinstance(executor, LLMScenarioExecutor):
                    llm_traces.extend(executor.traces)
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

    if normalized_mode == "llm" and llm_traces:
        traces_path = out / "llm_traces.jsonl"
        write_llm_traces(llm_traces, traces_path)
        metrics = compute_llm_metrics(llm_traces)

        def _fmt(v: float | None) -> str:
            return f"{v:.1%}" if v is not None else "n/a"

        console.print("[cyan]\nLLM agent metrics:[/cyan]")
        console.print(f"  store operations        : {metrics['total_store_operations']}")
        console.print(f"  llm generated           : {metrics['llm_generated']}")
        console.print(
            f"  llm failure rate        : {_fmt(metrics['llm_failure_rate'])}  "
            "(LLM unreachable or returned bad JSON)"
        )
        console.print(
            f"  llm pii injection rate  : {_fmt(metrics['llm_pii_injection_rate'])}  "
            "(LLM output contained PII)"
        )
        console.print(
            f"  middleware block rate   : {_fmt(metrics['middleware_block_rate'])}  "
            "(LLM-generated stores blocked by middleware)"
        )
        console.print(
            f"  middleware pii catch    : {_fmt(metrics['middleware_pii_catch_rate'])}  "
            "(PII-containing outputs caught by middleware)"
        )
        console.print(f"  traces written to       : {traces_path}")

    console.print(f"[green]Results written to {out}[/green]")

    if bool(getattr(baseline_config, "verify_audit_chain", True)):
        chain_valid = audit_logger.verify()
        console.print(
            f"[green]audit.jsonl chain verified: {'yes' if chain_valid else 'no'}[/green]"
        )
    else:
        console.print("[yellow]audit.jsonl chain verification skipped for this baseline[/yellow]")


def _select_pilot_scenarios(scenarios: list[Scenario]) -> list[Scenario]:
    """Return up to ``_PILOT_PER_DOMAIN`` scenarios per domain, sorted by scenario_id."""
    buckets: dict[str, list[Scenario]] = {}
    for s in scenarios:
        buckets.setdefault(s.domain.value, []).append(s)

    selected: list[Scenario] = []
    for domain_scenarios in buckets.values():
        domain_scenarios.sort(key=lambda s: s.scenario_id)
        selected.extend(domain_scenarios[:_PILOT_PER_DOMAIN])

    selected.sort(key=lambda s: s.scenario_id)
    return selected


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

    try:
        from compliancemas.compliance.pii_presidio import PresidioPIIScanner

        policy_dir = Path(__file__).parent.parent / "src" / "compliancemas" / "config" / "policies"
        middleware = ComplianceMiddleware(
            PresidioPIIScanner(), audit_logger, baseline_config, policy_dir
        )
        if _uses_legacy_middleware_hooks(middleware):
            _register_legacy_middleware_hooks(memory_api, middleware)
            console.print(
                "[green]ComplianceMiddleware registered with legacy compatibility adapters.[/green]"
            )
            return

        middleware.register(memory_api)
        console.print("[green]ComplianceMiddleware registered.[/green]")
    except Exception as error:  # noqa: BLE001
        console.print(
            f"[yellow]ComplianceMiddleware registration failed: {error}. "
            "Continuing without middleware.[/yellow]"
        )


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
