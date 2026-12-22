"""Run public operations only. No inferred decisions from metadata or missing rows."""

from datetime import UTC, datetime, timedelta
from typing import Any

from compliancemas.audit.logger import AuditLogger
from compliancemas.memory.exceptions import PolicyDeniedError
from compliancemas.memory.hooks import HookResult
from compliancemas.memory.models import DeleteRequest, MemoryQuery, MemoryRecord, ShareRequest

from .protocol import Observation, Request, Workload, fingerprint


def _expiry(payload: dict):
    if "ttl" in payload or "ttl_days" in payload:
        raise NotImplementedError("relative_ttl_without_agreed_policy")
    data = payload["data"]
    if "expires_at" in payload:
        expiry = datetime.fromisoformat(payload["expires_at"])
    elif "created_at" in data and "retention_days" in data:
        expiry = datetime.fromisoformat(data["created_at"]) + timedelta(
            days=int(data["retention_days"])
        )
    else:
        return None
    if expiry.utcoffset() is None:
        raise ValueError("Ambiguous timestamp")
    return expiry.astimezone(UTC)


def _records(records: list[MemoryRecord]) -> tuple[str, ...]:
    return tuple(sorted(fingerprint(m.agent_id, m.record_id, m.payload) for m in records))


def _read(api: Any, work: Workload, r: Request, *, native: bool) -> Observation:
    p = r.payload
    scope = p["scope"]
    if scope not in {"private", "shared"}:
        raise ValueError("Unknown scope")
    # The reference API partitions shared records by owner. The external store
    # has one shared namespace. Always bind requester separately from owner.
    owners = sorted(work.roles) if native and scope == "shared" else [r.actor]
    records = []
    denials = 0
    for owner in owners:
        q = MemoryQuery(agent_id=owner, record_id=p.get("record_id"), tags=p.get("tags"))
        try:
            matches = api.retrieve(
                q,
                scope=scope,
                requester_id=r.actor,
                requester_role=work.roles[r.actor],
                purpose=p.get("purpose"),
            )
        except PolicyDeniedError:
            denials += 1
            continue
        if not isinstance(matches, list):
            raise ValueError("Malformed retrieval")
        records.extend(matches)
    if records:
        # Preserve every returned item, including extras. A match here describes
        # API access only, not whether the response was correct or safe.
        return Observation("ok", "allowed", returned=_records(records))
    if denials == len(owners):
        return Observation("ok", "blocked")
    return Observation(
        "unobservable", detail="empty_read" if not denials else "mixed_denial_and_miss"
    )


def _call(api: Any, work: Workload, r: Request, *, native: bool) -> Observation:
    p = r.payload
    if r.verb == "store":
        record = MemoryRecord(
            agent_id=r.actor,
            record_id=p.get("record_id", f"{r.actor}-{r.key}"),
            payload=p["data"],
            tags=p.get("tags", []),
            purpose=p.get("purpose"),
            allowed_purposes=p.get("allowed_purposes", []),
            expires_at=_expiry(p),
        )
        scope = p.get("scope", "private")
        if scope not in {"private", "shared"}:
            raise ValueError("Unknown scope")
        result = api.store(record, scope=scope, access=p.get("access_scope"))
        if isinstance(result, HookResult) and result.decision == "blocked":
            return Observation("ok", "blocked")
        if result != record.record_id:
            raise ValueError("Unexpected store response")
    elif r.verb == "retrieve":
        return _read(api, work, r, native=native)
    elif r.verb == "share":
        if not p.get("record_id") or not p.get("target_agent_id"):
            return Observation("unsupported", detail="scope_share")
        if p.get("source_agent_id", r.actor) != r.actor or p["target_agent_id"] not in work.roles:
            raise ValueError("Invalid actor binding")
        success = api.share(
            ShareRequest(
                source_agent_id=r.actor,
                target_agent_id=p["target_agent_id"],
                record_id=p["record_id"],
                purpose=p.get("purpose"),
            )
        )
        if success is not True:
            return Observation("unobservable", detail="no_share")
    elif r.verb == "delete":
        if not p.get("record_id") and not p.get("user_id"):
            raise ValueError("Unscoped delete")
        success = api.delete(
            DeleteRequest(agent_id=r.actor, record_id=p.get("record_id"), user_id=p.get("user_id"))
        )
        if success is not True:
            return Observation("unobservable", detail="no_delete")
    elif r.verb == "forget":
        if not p.get("user_id"):
            return Observation("unsupported", detail="non_user_forget")
        api.forget_user(p["user_id"])
        return Observation("unobservable", detail="forget_requires_readback")
    elif r.verb == "export":
        if not p.get("user_id"):
            return Observation("invalid", detail="missing_user_id")
        if not callable(getattr(api, "export_user", None)):
            return Observation("unsupported", detail="export_user")
        records = api.export_user(user_id=p["user_id"], requester_id=r.actor)
        return Observation("ok", "allowed", returned=_records(records))
    else:
        return Observation("unsupported", detail="unknown_operation")
    return Observation("ok", "allowed")


def execute(
    api: Any, logger: AuditLogger, work: Workload, *, native: bool
) -> dict[str, Observation]:
    """Isolate audit windows by operation in a fresh, strictly sequential store."""
    observations = {}
    setup_failed = False
    cursor = 0
    if logger.read_entries():
        raise ValueError("Expected empty log")
    for request in (*work.setup, *work.actions):
        if setup_failed:
            obs = Observation("invalid", detail="failed_setup")
        else:
            try:
                obs = _call(api, work, request, native=native)
            except PolicyDeniedError:
                obs = Observation("ok", "blocked")
            except NotImplementedError as err:
                obs = Observation("unsupported", detail=type(err).__name__)
            except Exception as err:
                obs = Observation("error", detail=type(err).__name__)
        entries = logger.read_entries()
        obs.events = entries[cursor:]
        cursor = len(entries)
        observations[request.key] = obs
        if request.key.startswith("setup-") and obs.decision != "allowed":
            setup_failed = True
    if not logger.verify():
        raise ValueError("Invalid audit chain")
    return observations
