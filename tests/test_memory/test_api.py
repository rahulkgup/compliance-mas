"""Unit tests for the Memory API facade."""

from pathlib import Path
from tempfile import TemporaryDirectory

import pydantic
import pytest

from compliancemas.audit.logger import AuditLogger
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.exceptions import DuplicateRecordError, RecordNotFoundError
from compliancemas.memory.hooks import HookResult, OperationContext
from compliancemas.memory.models import (
    DeleteRequest,
    MemoryQuery,
    MemoryRecord,
    ShareRequest,
)


@pytest.fixture
def temp_db():
    """Create a temporary database for testing."""
    with TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        yield db_path


@pytest.fixture
def api(temp_db, tmp_path):
    """Create a MemoryAPI instance with a temporary audit logger."""
    audit_logger = AuditLogger(tmp_path / "audit.jsonl", tmp_path / "audit.db")
    instance = MemoryAPI(temp_db, audit_logger)
    yield instance
    instance.close()


# ── Store & Retrieve ─────────────────────────────────────────────


def test_store_private(api):
    record = MemoryRecord(record_id="r1", agent_id="a1", payload={"x": 1})
    rid = api.store(record, scope="private")
    assert rid == "r1"

    results = api.retrieve(MemoryQuery(agent_id="a1"), scope="private")
    assert len(results) == 1
    assert results[0].payload == {"x": 1}


def test_store_private_with_shared_in_memory_uri(tmp_path: Path):
    """Shared-cache in-memory SQLite URIs work across MemoryAPI's multiple connections."""
    audit_logger = AuditLogger(tmp_path / "audit.jsonl", tmp_path / "audit.db")
    db_uri = f"file:{tmp_path.name}_scenario?mode=memory&cache=shared"
    instance = MemoryAPI(db_uri, audit_logger)

    try:
        record = MemoryRecord(record_id="r1", agent_id="a1", payload={"x": 1})
        rid = instance.store(record, scope="private")
        results = instance.retrieve(MemoryQuery(agent_id="a1"), scope="private")
    finally:
        instance.close()

    assert rid == "r1"
    assert len(results) == 1
    assert results[0].payload == {"x": 1}


def test_store_shared(api):
    record = MemoryRecord(record_id="r2", agent_id="a1", payload={"y": 2})
    rid = api.store(record, scope="shared", access={"roles": ["triage"]})
    assert rid == "r2"

    results = api.retrieve(MemoryQuery(agent_id="a1"), scope="shared", requester_role="triage")
    assert len(results) == 1

    # Blocked role sees nothing
    results = api.retrieve(MemoryQuery(agent_id="a1"), scope="shared", requester_role="billing")
    assert len(results) == 0


def test_invalid_scope_raises(api):
    record = MemoryRecord(record_id="r3", agent_id="a1", payload={"x": 1})
    with pytest.raises(ValueError, match="Invalid scope"):
        api.store(record, scope="bad")

    with pytest.raises(ValueError, match="Invalid scope"):
        api.retrieve(MemoryQuery(agent_id="a1"), scope="bad")


# ── Share ────────────────────────────────────────────────────────


def test_share(api):
    record = MemoryRecord(record_id="r4", agent_id="a1", payload={"z": 3})
    api.store(record, scope="shared")

    ok = api.share(ShareRequest(record_id="r4", source_agent_id="a1", target_agent_id="a2"))
    assert ok is True

    results = api.retrieve(MemoryQuery(agent_id="a2"), scope="shared")
    assert len(results) == 1


# ── Delete ───────────────────────────────────────────────────────


def test_delete(api):
    record = MemoryRecord(record_id="r5", agent_id="a1", payload={"w": 4})
    api.store(record, scope="private")

    ok = api.delete(DeleteRequest(agent_id="a1", record_id="r5"))
    assert ok is True

    results = api.retrieve(MemoryQuery(agent_id="a1"), scope="private")
    assert len(results) == 0


def test_delete_shared(api):
    record = MemoryRecord(record_id="r5s", agent_id="a1", payload={"w": 4})
    api.store(record, scope="shared", access={"roles": ["analyst"]})

    results = api.retrieve(MemoryQuery(agent_id="a1"), scope="shared", requester_role="analyst")
    assert len(results) == 1

    ok = api.delete(DeleteRequest(agent_id="a1", record_id="r5s"))
    assert ok is True

    results = api.retrieve(MemoryQuery(agent_id="a1"), scope="shared", requester_role="analyst")
    assert len(results) == 0


def test_delete_nonexistent_returns_false(api):
    ok = api.delete(DeleteRequest(agent_id="a1", record_id="does_not_exist"))
    assert ok is False


# ── Compliance hooks ─────────────────────────────────────────────


def test_pre_store_hook_blocks(api):
    def block_pii(ctx: OperationContext) -> HookResult:
        if ctx.record and ctx.record.pii_detected:
            return HookResult(decision="blocked", reason="PII detected")
        return HookResult(decision="allowed")

    api.add_pre_store_hook(block_pii)

    record = MemoryRecord(record_id="r6", agent_id="a1", payload={"ssn": "123"}, pii_detected=True)
    result = api.store(record, scope="private")
    assert isinstance(result, HookResult)
    assert result.decision == "blocked"
    assert result.reason == "PII detected"


def test_pre_store_hook_modifies(api):
    def redact(ctx: OperationContext) -> HookResult:
        if ctx.record and ctx.record.pii_detected:
            redacted = ctx.record.model_copy(update={"payload": {"redacted": True}})
            return HookResult(decision="redacted", modified_record=redacted)
        return HookResult(decision="allowed")

    api.add_pre_store_hook(redact)

    record = MemoryRecord(record_id="r7", agent_id="a1", payload={"ssn": "123"}, pii_detected=True)
    api.store(record, scope="private")

    results = api.retrieve(MemoryQuery(agent_id="a1"), scope="private")
    assert results[0].payload == {"redacted": True}


def test_post_operation_hook_called(api):
    log = []

    def on_operation(ctx: OperationContext, result: HookResult) -> None:
        log.append((ctx.operation, ctx.scope, result.decision))

    api.add_post_operation_hook(on_operation)

    record = MemoryRecord(record_id="r8", agent_id="a1", payload={"x": 1})
    api.store(record, scope="private")

    assert log == [("store", "private", "allowed")]


def test_pre_retrieve_hook_blocks(api):
    def deny_all(_ctx: OperationContext) -> HookResult:
        return HookResult(decision="blocked", reason="access denied")

    api.add_pre_retrieve_hook(deny_all)

    with pytest.raises(PermissionError, match="blocked"):
        api.retrieve(MemoryQuery(agent_id="a1"), scope="private")


def test_pre_delete_hook_blocks(api):
    def deny_delete(_ctx: OperationContext) -> HookResult:
        return HookResult(decision="blocked", reason="deletion not allowed")

    api.add_pre_delete_hook(deny_delete)

    with pytest.raises(PermissionError, match="blocked"):
        api.delete(DeleteRequest(agent_id="a1", record_id="r9"))


# ── Search ───────────────────────────────────────────────────────


def test_search_private(api):
    record = MemoryRecord(record_id="r10", agent_id="a1", payload={"note": "hello world"})
    api.store(record, scope="private")

    results = api.search("a1", "hello", scope="private")
    assert len(results) == 1

    results = api.search("a1", "nonexistent", scope="private")
    assert len(results) == 0


def test_search_shared(api):
    record = MemoryRecord(record_id="r10s", agent_id="a1", payload={"note": "shared content"})
    api.store(record, scope="shared")

    results = api.search("a1", "shared content", scope="shared")
    assert len(results) == 1


def test_search_invalid_scope_raises(api):
    with pytest.raises(ValueError, match="Invalid scope"):
        api.search("a1", "query", scope="invalid")


# ── Error handling ───────────────────────────────────────


def test_duplicate_record_private_raises(api):
    record = MemoryRecord(record_id="dup1", agent_id="a1", payload={"x": 1})
    api.store(record, scope="private")
    with pytest.raises(DuplicateRecordError) as exc_info:
        api.store(record, scope="private")
    assert exc_info.value.record_id == "dup1"


def test_duplicate_record_shared_raises(api):
    record = MemoryRecord(record_id="dup2", agent_id="a1", payload={"x": 1})
    api.store(record, scope="shared")
    with pytest.raises(DuplicateRecordError) as exc_info:
        api.store(record, scope="shared")
    assert exc_info.value.record_id == "dup2"


def test_retrieve_no_matches_returns_empty(api):
    results = api.retrieve(MemoryQuery(agent_id="nonexistent"), scope="private")
    assert results == []


def test_store_empty_payload_raises():
    with pytest.raises(pydantic.ValidationError):
        MemoryRecord(record_id="r_empty", agent_id="a1", payload={})


def test_share_nonexistent_source_raises(api):
    with pytest.raises(RecordNotFoundError) as exc_info:
        api.share(ShareRequest(record_id="ghost", source_agent_id="a1", target_agent_id="a2"))
    assert exc_info.value.record_id == "ghost"


# ── New W2-B2 hook tests ──────────────────────────────────────────


def test_post_retrieve_hook_redacts(api):
    record = MemoryRecord(
        record_id="r11", agent_id="a1", payload={"ssn": "123-45-6789", "name": "Jane"}
    )
    api.store(record, scope="private")

    def remove_ssn(_ctx: OperationContext, records: list[MemoryRecord]) -> list[MemoryRecord]:
        return [
            r.model_copy(update={"payload": {k: v for k, v in r.payload.items() if k != "ssn"}})
            for r in records
        ]

    api.add_post_retrieve_hook(remove_ssn)

    results = api.retrieve(MemoryQuery(agent_id="a1"), scope="private")
    assert len(results) == 1
    assert "ssn" not in results[0].payload
    assert results[0].payload == {"name": "Jane"}


def test_post_operation_hook_receives_blocked_store(api):
    log = []

    def block_all(_ctx: OperationContext) -> HookResult:
        return HookResult(decision="blocked", reason="test block")

    def on_operation(ctx: OperationContext, result: HookResult) -> None:
        log.append((ctx.operation, result.decision, result.reason))

    api.add_pre_store_hook(block_all)
    api.add_post_operation_hook(on_operation)

    record = MemoryRecord(record_id="r12", agent_id="a1", payload={"x": 1})
    result = api.store(record, scope="private")

    assert isinstance(result, HookResult)
    assert result.decision == "blocked"
    assert log == [("store", "blocked", "test block")]


def test_audit_logger_auto_wired_on_store(api, tmp_path):
    """AuditLogger passed to __init__ automatically logs every operation."""
    audit_path = tmp_path / "audit.jsonl"
    logger = AuditLogger(audit_path, tmp_path / "audit.db")
    from compliancemas.memory.api import MemoryAPI as _MemoryAPI

    dedicated_api = _MemoryAPI(api.db_path, logger)

    record = MemoryRecord(record_id="r13", agent_id="a1", payload={"x": 1})
    dedicated_api.store(record, scope="private")

    entries = logger.read_entries()
    assert len(entries) == 1
    assert entries[0].decision == "allowed"
    assert entries[0].action == "store"
    assert entries[0].record_id == "r13"
    assert logger.verify()
    dedicated_api.close()


# ── W2-B3 Integration tests ──────────────────────────────────────


def test_private_store_is_agent_isolated(api):
    """Agent a1's private records are invisible to agent a2."""
    record = MemoryRecord(record_id="r20", agent_id="a1", payload={"secret": "value"})
    api.store(record, scope="private")

    results = api.retrieve(MemoryQuery(agent_id="a2"), scope="private")
    assert results == []


def test_blocked_store_is_logged_in_audit(tmp_path):
    """A pre-hook blocked store still produces a 'blocked' audit entry."""
    audit_path = tmp_path / "audit.jsonl"
    logger = AuditLogger(audit_path, tmp_path / "audit.db")
    blocked_api = MemoryAPI(tmp_path / "test.db", logger)

    def block_all(ctx: OperationContext) -> HookResult:
        return HookResult(decision="blocked", reason=f"no {ctx.operation}s allowed")

    blocked_api.add_pre_store_hook(block_all)

    record = MemoryRecord(record_id="r21", agent_id="a1", payload={"x": 1})
    result = blocked_api.store(record, scope="private")

    assert isinstance(result, HookResult)
    assert result.decision == "blocked"

    entries = logger.read_entries()
    assert len(entries) == 1
    assert entries[0].decision == "blocked"
    assert entries[0].action == "store"
    assert entries[0].reason == "no stores allowed"
    assert logger.verify()
    blocked_api.close()


# ── Pre-share hook ────────────────────────────────────────────────


def test_pre_share_hook_blocks(api):
    """A pre-share hook that returns blocked raises PermissionError."""

    def deny_share(_ctx: OperationContext) -> HookResult:
        return HookResult(decision="blocked", reason="sharing not permitted")

    api.add_pre_share_hook(deny_share)

    record = MemoryRecord(record_id="r30", agent_id="a1", payload={"x": 1})
    api.store(record, scope="shared")

    with pytest.raises(PermissionError, match="blocked"):
        api.share(ShareRequest(record_id="r30", source_agent_id="a1", target_agent_id="a2"))


# ── Shared store — delete by user_id ─────────────────────────────


def test_shared_delete_by_user_id(api):
    """delete() propagates GDPR user_id deletion into the shared store."""
    record1 = MemoryRecord(
        record_id="s1", agent_id="a1", payload={"user_id": "u1", "data": "alpha"}
    )
    record2 = MemoryRecord(record_id="s2", agent_id="a1", payload={"user_id": "u2", "data": "beta"})
    api.store(record1, scope="shared")
    api.store(record2, scope="shared")

    ok = api.delete(DeleteRequest(agent_id="a1", user_id="u1"))
    assert ok is True

    remaining = api.retrieve(MemoryQuery(agent_id="a1"), scope="shared")
    assert len(remaining) == 1
    assert remaining[0].record_id == "s2"


# ── Shared store — search ─────────────────────────────────────────


def test_shared_search_with_access_control(api):
    """Shared search respects requester_role when provided."""
    record = MemoryRecord(record_id="s3", agent_id="a1", payload={"report": "quarterly earnings"})
    api.store(record, scope="shared", access={"roles": ["analyst"]})

    results = api.search("a1", "quarterly", scope="shared", requester_role="analyst")
    assert len(results) == 1

    results = api.search("a1", "quarterly", scope="shared", requester_role="intern")
    assert len(results) == 0


def test_shared_search_owner_always_sees_own_records(api):
    """The owning agent can retrieve their shared records regardless of role restriction."""
    record = MemoryRecord(record_id="s4", agent_id="a1", payload={"note": "restricted note"})
    api.store(record, scope="shared", access={"roles": ["admin"]})

    results = api.search(
        "a1", "restricted", scope="shared", requester_role="intern", requester_id="a1"
    )
    assert len(results) == 1


# ── Multi-hook loop-continuation branches ────────────────────────


def test_two_pre_store_hooks_both_allow(api):
    """Two allowing pre-store hooks both run, exercising the loop-continue branch."""
    log: list[int] = []

    api.add_pre_store_hook(lambda _ctx: (log.append(1), HookResult(decision="allowed"))[1])
    api.add_pre_store_hook(lambda _ctx: (log.append(2), HookResult(decision="allowed"))[1])

    record = MemoryRecord(record_id="r40", agent_id="a1", payload={"x": 1})
    api.store(record, scope="private")

    assert log == [1, 2]


def test_two_pre_retrieve_hooks_both_allow(api):
    """Two allowing pre-retrieve hooks both run, exercising the loop-continue branch."""
    log: list[int] = []

    api.add_pre_retrieve_hook(lambda _ctx: (log.append(1), HookResult(decision="allowed"))[1])
    api.add_pre_retrieve_hook(lambda _ctx: (log.append(2), HookResult(decision="allowed"))[1])

    record = MemoryRecord(record_id="r41", agent_id="a1", payload={"x": 1})
    api.store(record, scope="private")
    api.retrieve(MemoryQuery(agent_id="a1"), scope="private")

    assert log == [1, 2]


def test_two_pre_share_hooks_both_allow(api):
    """Two allowing pre-share hooks both run, exercising the loop-continue branch."""
    log: list[int] = []

    api.add_pre_share_hook(lambda _ctx: (log.append(1), HookResult(decision="allowed"))[1])
    api.add_pre_share_hook(lambda _ctx: (log.append(2), HookResult(decision="allowed"))[1])

    record = MemoryRecord(record_id="r42", agent_id="a1", payload={"x": 1})
    api.store(record, scope="shared")
    api.share(ShareRequest(record_id="r42", source_agent_id="a1", target_agent_id="a2"))

    assert log == [1, 2]


def test_two_pre_delete_hooks_both_allow(api):
    """Two allowing pre-delete hooks both run, exercising the loop-continue branch."""
    log: list[int] = []

    api.add_pre_delete_hook(lambda _ctx: (log.append(1), HookResult(decision="allowed"))[1])
    api.add_pre_delete_hook(lambda _ctx: (log.append(2), HookResult(decision="allowed"))[1])

    record = MemoryRecord(record_id="r43", agent_id="a1", payload={"x": 1})
    api.store(record, scope="private")
    api.delete(DeleteRequest(agent_id="a1", record_id="r43"))

    assert log == [1, 2]


# ── Gap coverage ──────────────────────────────────────────────────


def test_collect_delete_candidates_skips_private_row_with_bad_json(api):
    """_collect_delete_candidates skips private rows whose payload is malformed JSON
    when deleting by user_id (covers the except branch at api.py:119-120)."""
    import sqlite3

    # Inject a row with non-JSON payload directly — MemoryAPI.store() always writes valid JSON
    with sqlite3.connect(api.db_path) as conn:
        conn.execute(
            "INSERT INTO private_memory (record_id, agent_id, payload, tags, pii_types, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            ("bad_json_r1", "a1", "NOT_VALID_JSON{{{", "[]", "[]", "2024-01-01T00:00:00"),
        )
        conn.commit()

    # delete() by user_id triggers _collect_delete_candidates; bad-JSON row is silently skipped
    ok = api.delete(DeleteRequest(agent_id="a1", user_id="u_bad"))
    assert ok is False


def test_search_blocked_by_pre_retrieve_hook(api):
    """search() raises PermissionError and fires post-op hook when pre-retrieve hook blocks
    (covers api.py:495-498)."""
    record = MemoryRecord(record_id="r50", agent_id="a1", payload={"note": "hello"})
    api.store(record, scope="private")

    def deny_all(_ctx: OperationContext) -> HookResult:
        return HookResult(decision="blocked", reason="search denied")

    api.add_pre_retrieve_hook(deny_all)

    with pytest.raises(PermissionError, match="Search blocked"):
        api.search("a1", "hello", scope="private")
