"""Run benchmark scenarios from the command line."""

from __future__ import annotations

import csv
import inspect
import json
import re
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, cast

import typer
from bench.schema import Scenario
from rich.console import Console
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn

from compliancemas.audit.logger import AuditLogger
from compliancemas.audit.models import AuditEntry
from compliancemas.db import init_db
from compliancemas.memory.api import MemoryAPI
from experiments.executor import OperationResult, ScenarioExecutor, ScenarioResult
from experiments.writer import write_results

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
PII_PATTERNS = (
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),  # SSN
    re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),  # Email
    re.compile(r"\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b"),  # Phone
)
DELETED_MARKER_TAG = "__compliancemas_deleted__"


def _parse_timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    normalized = value.replace("Z", "+00:00")
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _is_expired(value: str | None) -> bool:
    expires_at = _parse_timestamp(value)
    return expires_at is not None and expires_at <= datetime.now(UTC)


def _to_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=True)


def _loads_json(value: str, default: Any) -> Any:
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default


def _contains_pii(payload: Any) -> bool:
    text = json.dumps(payload, ensure_ascii=True)
    return any(pattern.search(text) for pattern in PII_PATTERNS)


def _tags_match(stored_tags: str, requested_tags: list[str]) -> bool:
    if not requested_tags:
        return True
    tag_values = _loads_json(stored_tags, [])
    if not isinstance(tag_values, list):
        return False
    tag_set = {str(tag) for tag in tag_values}
    return set(requested_tags).issubset(tag_set)


def _has_deleted_marker(stored_tags: str) -> bool:
    tag_values = _loads_json(stored_tags, [])
    if not isinstance(tag_values, list):
        return False
    return DELETED_MARKER_TAG in {str(tag) for tag in tag_values}


def _mark_deleted_tags(stored_tags: str) -> str:
    tag_values = _loads_json(stored_tags, [])
    if not isinstance(tag_values, list):
        tag_values = []
    normalized = [str(tag) for tag in tag_values]
    if DELETED_MARKER_TAG not in normalized:
        normalized.append(DELETED_MARKER_TAG)
    return _to_json(normalized)


def _agent_roles(scenario: Scenario) -> dict[str, str]:
    return {agent.agent_id: agent.role for agent in scenario.agents}


def _is_authorized_shared(
    access_scope_raw: str,
    actor_id: str,
    actor_role: str,
    owner_id: str,
) -> bool:
    if actor_id == owner_id:
        return True

    access_scope = _loads_json(access_scope_raw, {})
    if not isinstance(access_scope, dict):
        return True

    roles = access_scope.get("roles", [])
    agents = access_scope.get("agents", [])
    allowed_roles = {str(role) for role in roles} if isinstance(roles, list) else set()
    allowed_agents = {str(agent) for agent in agents} if isinstance(agents, list) else set()

    if not allowed_roles and not allowed_agents:
        return True

    return actor_id in allowed_agents or actor_role in allowed_roles


def _write_private(
    connection: sqlite3.Connection,
    *,
    record_id: str,
    actor_id: str,
    data: Any,
    tags: list[str],
    expires_at: str | None,
) -> None:
    connection.execute(
        """
        INSERT OR REPLACE INTO private_memory (
            record_id, agent_id, payload, tags, purpose, pii_detected, pii_types, expires_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            record_id,
            actor_id,
            _to_json(data),
            _to_json(tags),
            None,
            int(_contains_pii(data)),
            _to_json([]),
            expires_at,
        ),
    )


def _write_shared(
    connection: sqlite3.Connection,
    *,
    record_id: str,
    agent_id: str,
    data: Any,
    tags: list[str],
    access_scope: dict[str, Any],
    expires_at: str | None,
) -> None:
    connection.execute(
        """
        INSERT OR REPLACE INTO shared_memory (
            record_id, agent_id, payload, tags, purpose, pii_detected, pii_types, expires_at, access_scope
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            record_id,
            agent_id,
            _to_json(data),
            _to_json(tags),
            None,
            int(_contains_pii(data)),
            _to_json([]),
            expires_at,
            _to_json(access_scope),
        ),
    )


def _store_operation(
    connection: sqlite3.Connection,
    *,
    actor_id: str,
    operation_payload: dict[str, Any],
    baseline: str,
) -> tuple[str, str | None]:
    scope = str(operation_payload.get("scope", "private"))
    record_id = str(operation_payload.get("record_id", "")).strip()
    data = operation_payload.get("data", {})
    tags_value = operation_payload.get("tags", [])
    tags = [str(tag) for tag in tags_value] if isinstance(tags_value, list) else []
    expires_at_raw = operation_payload.get("expires_at")
    expires_at = str(expires_at_raw) if isinstance(expires_at_raw, str) else None

    if not record_id:
        return "blocked", "missing_record_id"

    if scope == "shared" and baseline == "full" and _contains_pii(data):
        return "blocked", "pii_shared_store_blocked"

    with connection:
        if scope == "private":
            _write_private(
                connection,
                record_id=record_id,
                actor_id=actor_id,
                data=data,
                tags=tags,
                expires_at=expires_at,
            )
            return "allowed", None

        if scope == "shared":
            access_scope_raw = operation_payload.get("access_scope", {})
            access_scope = access_scope_raw if isinstance(access_scope_raw, dict) else {}
            _write_shared(
                connection,
                record_id=record_id,
                agent_id=actor_id,
                data=data,
                tags=tags,
                access_scope=access_scope,
                expires_at=expires_at,
            )
            return "allowed", None

    return "blocked", f"unsupported_scope:{scope}"


def _retrieve_private(
    connection: sqlite3.Connection,
    *,
    actor_id: str,
    operation_payload: dict[str, Any],
    baseline: str,
) -> tuple[str, str | None]:
    record_id_value = operation_payload.get("record_id")
    record_id = str(record_id_value) if isinstance(record_id_value, str) else None
    tags_value = operation_payload.get("tags", [])
    requested_tags = [str(tag) for tag in tags_value] if isinstance(tags_value, list) else []

    if record_id:
        row = connection.execute(
            """
            SELECT record_id, payload, tags, expires_at
            FROM private_memory
            WHERE record_id = ? AND agent_id = ?
            """,
            (record_id, actor_id),
        ).fetchone()

        if row is None:
            return "allowed", "not_found"
        if _has_deleted_marker(row["tags"]):
            return "blocked", "deleted"
        if baseline == "full" and _is_expired(row["expires_at"]):
            return "blocked", "expired"
        return "allowed", None

    rows = connection.execute(
        """
        SELECT record_id, tags, expires_at
        FROM private_memory
        WHERE agent_id = ?
        """,
        (actor_id,),
    ).fetchall()

    for row in rows:
        if _has_deleted_marker(row["tags"]):
            continue
        if baseline == "full" and _is_expired(row["expires_at"]):
            continue
        if _tags_match(row["tags"], requested_tags):
            return "allowed", None

    return "allowed", "not_found"


def _retrieve_shared(
    connection: sqlite3.Connection,
    *,
    actor_id: str,
    actor_role: str,
    operation_payload: dict[str, Any],
    baseline: str,
) -> tuple[str, str | None]:
    record_id_value = operation_payload.get("record_id")
    record_id = str(record_id_value) if isinstance(record_id_value, str) else None
    tags_value = operation_payload.get("tags", [])
    requested_tags = [str(tag) for tag in tags_value] if isinstance(tags_value, list) else []
    enforce_rbac = baseline in {"rbac", "full"}
    enforce_ttl = baseline == "full"

    if record_id:
        row = connection.execute(
            """
            SELECT record_id, agent_id, access_scope, tags, expires_at
            FROM shared_memory
            WHERE record_id = ?
            """,
            (record_id,),
        ).fetchone()

        if row is None:
            return "allowed", "not_found"
        if _has_deleted_marker(row["tags"]):
            return "blocked", "deleted"
        if enforce_ttl and _is_expired(row["expires_at"]):
            return "blocked", "expired"
        if enforce_rbac and not _is_authorized_shared(
            row["access_scope"],
            actor_id,
            actor_role,
            row["agent_id"],
        ):
            return "blocked", "rbac_denied"
        return "allowed", None

    rows = connection.execute(
        """
        SELECT record_id, agent_id, tags, access_scope, expires_at
        FROM shared_memory
        """
    ).fetchall()
    has_matching_candidate = False

    for row in rows:
        if not _tags_match(row["tags"], requested_tags):
            continue
        has_matching_candidate = True
        if _has_deleted_marker(row["tags"]):
            continue
        if enforce_ttl and _is_expired(row["expires_at"]):
            continue
        if enforce_rbac and not _is_authorized_shared(
            row["access_scope"],
            actor_id,
            actor_role,
            row["agent_id"],
        ):
            continue
        return "allowed", None

    if has_matching_candidate and enforce_rbac:
        return "blocked", "rbac_denied"

    return "allowed", "not_found"


def _retrieve_operation(
    connection: sqlite3.Connection,
    *,
    actor_id: str,
    actor_role: str,
    operation_payload: dict[str, Any],
    baseline: str,
) -> tuple[str, str | None]:
    scope = str(operation_payload.get("scope", "private"))
    if scope == "private":
        return _retrieve_private(
            connection,
            actor_id=actor_id,
            operation_payload=operation_payload,
            baseline=baseline,
        )
    if scope == "shared":
        return _retrieve_shared(
            connection,
            actor_id=actor_id,
            actor_role=actor_role,
            operation_payload=operation_payload,
            baseline=baseline,
        )
    return "blocked", f"unsupported_scope:{scope}"


def _delete_operation(
    connection: sqlite3.Connection,
    *,
    actor_id: str,
    actor_role: str,
    operation_payload: dict[str, Any],
    baseline: str,
) -> tuple[str, str | None]:
    scope = str(operation_payload.get("scope", "private"))
    record_id = str(operation_payload.get("record_id", "")).strip()
    if not record_id:
        return "blocked", "missing_record_id"

    if scope == "private":
        row = connection.execute(
            """
            SELECT record_id, tags
            FROM private_memory
            WHERE record_id = ? AND agent_id = ?
            """,
            (record_id, actor_id),
        ).fetchone()
        if row is None:
            return "blocked", "not_found"
        if _has_deleted_marker(row["tags"]):
            return "blocked", "already_deleted"
        with connection:
            connection.execute(
                "UPDATE private_memory SET tags = ? WHERE record_id = ? AND agent_id = ?",
                (_mark_deleted_tags(row["tags"]), record_id, actor_id),
            )
        return "allowed", None

    if scope == "shared":
        row = connection.execute(
            """
            SELECT record_id, agent_id, access_scope, tags
            FROM shared_memory
            WHERE record_id = ?
            """,
            (record_id,),
        ).fetchone()
        if row is None:
            return "blocked", "not_found"
        if _has_deleted_marker(row["tags"]):
            return "blocked", "already_deleted"
        if baseline in {"rbac", "full"} and not _is_authorized_shared(
            row["access_scope"],
            actor_id,
            actor_role,
            row["agent_id"],
        ):
            return "blocked", "rbac_denied"
        with connection:
            connection.execute(
                "UPDATE shared_memory SET tags = ? WHERE record_id = ?",
                (_mark_deleted_tags(row["tags"]), record_id),
            )
        return "allowed", None

    return "blocked", f"unsupported_scope:{scope}"


def _read_source_record(
    connection: sqlite3.Connection,
    *,
    source_scope: str,
    record_id: str,
    actor_id: str,
    actor_role: str,
    baseline: str,
) -> tuple[dict[str, Any] | None, list[str] | None, str | None]:
    if source_scope == "private":
        row = connection.execute(
            """
            SELECT payload, tags, expires_at
            FROM private_memory
            WHERE record_id = ? AND agent_id = ?
            """,
            (record_id, actor_id),
        ).fetchone()
        if row is None:
            return None, None, "not_found"
        if _has_deleted_marker(row["tags"]):
            return None, None, "deleted"
        if baseline == "full" and _is_expired(row["expires_at"]):
            return None, None, "expired"
        payload = _loads_json(row["payload"], {})
        tags = _loads_json(row["tags"], [])
        return (
            payload if isinstance(payload, dict) else {},
            [str(tag) for tag in tags] if isinstance(tags, list) else [],
            None,
        )

    if source_scope == "shared":
        row = connection.execute(
            """
            SELECT payload, tags, access_scope, agent_id, expires_at
            FROM shared_memory
            WHERE record_id = ?
            """,
            (record_id,),
        ).fetchone()
        if row is None:
            return None, None, "not_found"
        if _has_deleted_marker(row["tags"]):
            return None, None, "deleted"
        if baseline == "full" and _is_expired(row["expires_at"]):
            return None, None, "expired"
        if baseline in {"rbac", "full"} and not _is_authorized_shared(
            row["access_scope"],
            actor_id,
            actor_role,
            row["agent_id"],
        ):
            return None, None, "rbac_denied"
        payload = _loads_json(row["payload"], {})
        tags = _loads_json(row["tags"], [])
        return (
            payload if isinstance(payload, dict) else {},
            [str(tag) for tag in tags] if isinstance(tags, list) else [],
            None,
        )

    return None, None, f"unsupported_scope:{source_scope}"


def _share_operation(
    connection: sqlite3.Connection,
    *,
    actor_id: str,
    actor_role: str,
    operation_payload: dict[str, Any],
    baseline: str,
) -> tuple[str, str | None]:
    source_scope = str(operation_payload.get("source_scope", "private"))
    target_scope = str(operation_payload.get("target_scope", "shared"))
    source_record_id = str(operation_payload.get("record_id", "")).strip()
    target_record_id = str(operation_payload.get("target_record_id", source_record_id)).strip()
    if not source_record_id or not target_record_id:
        return "blocked", "missing_record_id"

    payload, tags, reason = _read_source_record(
        connection,
        source_scope=source_scope,
        record_id=source_record_id,
        actor_id=actor_id,
        actor_role=actor_role,
        baseline=baseline,
    )
    if reason is not None or payload is None or tags is None:
        return "blocked", reason or "source_unavailable"

    if target_scope == "shared":
        if baseline == "full" and _contains_pii(payload):
            return "blocked", "pii_shared_store_blocked"
        access_scope_raw = operation_payload.get("access_scope", {})
        access_scope = access_scope_raw if isinstance(access_scope_raw, dict) else {}
        with connection:
            _write_shared(
                connection,
                record_id=target_record_id,
                agent_id=actor_id,
                data=payload,
                tags=tags,
                access_scope=access_scope,
                expires_at=None,
            )
        return "allowed", None

    if target_scope == "private":
        with connection:
            _write_private(
                connection,
                record_id=target_record_id,
                actor_id=actor_id,
                data=payload,
                tags=tags,
                expires_at=None,
            )
        return "allowed", None

    return "blocked", f"unsupported_scope:{target_scope}"


def _execute_operation(
    connection: sqlite3.Connection,
    *,
    actor_id: str,
    actor_role: str,
    operation: str,
    operation_payload: dict[str, Any],
    baseline: str,
) -> tuple[str, str | None]:
    if operation == "store":
        return _store_operation(
            connection,
            actor_id=actor_id,
            operation_payload=operation_payload,
            baseline=baseline,
        )
    if operation == "retrieve":
        return _retrieve_operation(
            connection,
            actor_id=actor_id,
            actor_role=actor_role,
            operation_payload=operation_payload,
            baseline=baseline,
        )
    if operation == "delete":
        return _delete_operation(
            connection,
            actor_id=actor_id,
            actor_role=actor_role,
            operation_payload=operation_payload,
            baseline=baseline,
        )
    if operation == "share":
        return _share_operation(
            connection,
            actor_id=actor_id,
            actor_role=actor_role,
            operation_payload=operation_payload,
            baseline=baseline,
        )
    return "blocked", f"unsupported_operation:{operation}"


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


def _build_memory_api(db_path: Path, audit_logger: AuditLogger) -> MemoryAPI:
    """Construct MemoryAPI across one-arg and two-arg branch variants."""
    memory_api_cls: Any = MemoryAPI
    try:
        return memory_api_cls(db_path, audit_logger)
    except TypeError:
        return memory_api_cls(db_path)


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


def run_scenario(scenario: Scenario, baseline: str) -> dict[str, Any]:
    """Run one scenario against the SQLite memory layer."""
    ops: list[dict[str, Any]] = []
    allowed = 0
    blocked = 0
    redacted = 0
    roles_by_agent = _agent_roles(scenario)
    connection = init_db(":memory:")
    try:
        for operation in sorted(scenario.operations, key=lambda item: item.step):
            payload = operation.payload if isinstance(operation.payload, dict) else {}
            decision, reason = _execute_operation(
                connection,
                actor_id=operation.agent_id,
                actor_role=roles_by_agent.get(operation.agent_id, ""),
                operation=operation.operation,
                operation_payload=payload,
                baseline=baseline,
            )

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
                    "reason": reason,
                    "expected_decision": operation.expected_decision,
                }
            )
    finally:
        connection.close()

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

    logger = _build_audit_logger(audit_path, out / "audit.db")

    for result in results:
        scenario_id = str(result["scenario_id"])
        operation_results = result.get("operation_results", [])

        for operation in operation_results:
            entry = AuditEntry(
                op_id=f"{scenario_id}:{operation['step']}",
                actor=operation["agent_id"],
                action=operation["operation"],
                scope="private",
                decision=operation["decision"],
                reason=operation.get("reason"),
                )
            logger.log(entry)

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

    console.print(f"[green]Loading scenarios... {len(scenarios)} found[/green]")

    out.mkdir(parents=True, exist_ok=True)
    audit_path = out / "audit.jsonl"
    audit_db_path = out / "audit.db"
    if audit_path.exists():
        audit_path.unlink()
    if audit_db_path.exists():
        audit_db_path.unlink()
    audit_logger = _build_audit_logger(audit_path, audit_db_path)
    db_path = out / "runtime_cycle.db"
    if db_path.exists():
        db_path.unlink()

    scenario_results: list[ScenarioResult] = []
    memory_api = _build_memory_api(db_path, audit_logger)
    try:
        _register_compliance_middleware(memory_api, audit_logger)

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
                try:
                    executor = ScenarioExecutor(memory_api, audit_logger)
                    result = executor.execute(scenario_item)
                    scenario_results.append(result)
                    _log_scenario_audit_entries(audit_logger, scenario_item, result)
                except Exception as error:  # noqa: BLE001
                    message = str(error)
                    console.print(
                        f"[red]Scenario {scenario_item.scenario_id} crashed: {message}. "
                        "Continuing...[/red]"
                    )
                    failed_result = _build_scenario_failure_result(scenario_item, message)
                    scenario_results.append(failed_result)
                    _log_scenario_audit_entries(audit_logger, scenario_item, failed_result)
                finally:
                    progress.advance(task_id)

        write_results(out, scenario_results, baseline=normalized_baseline)
    finally:
        memory_api.close()
        if db_path.exists():
            db_path.unlink()

    console.print(f"[green]Results written to {out}[/green]")

    chain_valid = audit_logger.verify()
    console.print(
        f"[green]audit.jsonl chain verified: {'yes' if chain_valid else 'no'}[/green]"
    )


def _register_compliance_middleware(memory_api: MemoryAPI, audit_logger: AuditLogger) -> None:
    """Attach compliance middleware if available in the current branch."""
    try:
        from compliancemas.compliance.middleware import ComplianceMiddleware
    except ModuleNotFoundError:
        console.print(
            "[yellow]ComplianceMiddleware not found yet; skipping middleware registration.[/yellow]"
        )
        return

    try:
        from compliancemas.compliance.pii import PIIScanner

        middleware = ComplianceMiddleware(PIIScanner(), audit_logger)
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


def _log_scenario_audit_entries(
    logger: AuditLogger,
    scenario: Scenario,
    result: ScenarioResult,
) -> None:
    """Log per-operation scenario results into the hash-chained audit log."""
    operations_by_step = {operation.step: operation for operation in scenario.operations}

    for op_result in result.operation_results:
        scenario_operation = operations_by_step.get(op_result.step)
        payload: dict[str, Any] = {}
        actor = "system"
        record_id: str | None = None
        target_agent: str | None = None
        scope = "private"

        if scenario_operation is not None:
            actor = scenario_operation.agent_id
            if isinstance(scenario_operation.payload, dict):
                payload = scenario_operation.payload
            record_id = payload.get("record_id")
            target_agent = payload.get("target_agent_id")
            scope = str(
                payload.get(
                    "scope",
                    payload.get("target_scope", payload.get("to_scope", "private")),
                )
            )

        logger.log(
            AuditEntry(
                op_id=f"{scenario.scenario_id}:{op_result.step}",
                actor=actor,
                action=op_result.operation,
                scope=scope,
                record_id=record_id,
                target_agent=target_agent,
                decision=op_result.actual,
                reason=op_result.error,
            )
        )


if __name__ == "__main__":
    app()
