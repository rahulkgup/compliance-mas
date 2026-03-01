"""Unit tests for the Memory API facade."""

from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from compliancemas.memory.api import MemoryAPI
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
def api(temp_db):
    """Create a MemoryAPI instance."""
    instance = MemoryAPI(temp_db)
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
    record = MemoryRecord(record_id="r3", agent_id="a1", payload={})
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
    def block_pii(record, _scope):
        if record.pii_detected:
            return None
        return record

    api.add_pre_store_hook(block_pii)

    record = MemoryRecord(record_id="r6", agent_id="a1", payload={"ssn": "123"}, pii_detected=True)
    with pytest.raises(PermissionError, match="blocked"):
        api.store(record, scope="private")


def test_pre_store_hook_modifies(api):
    def redact(record, _scope):
        if record.pii_detected:
            record = record.model_copy(update={"payload": {"redacted": True}})
        return record

    api.add_pre_store_hook(redact)

    record = MemoryRecord(record_id="r7", agent_id="a1", payload={"ssn": "123"}, pii_detected=True)
    api.store(record, scope="private")

    results = api.retrieve(MemoryQuery(agent_id="a1"), scope="private")
    assert results[0].payload == {"redacted": True}


def test_post_store_hook_called(api):
    audit_log = []

    def log_store(record, scope):
        audit_log.append((record.record_id, scope))

    api.add_post_store_hook(log_store)

    record = MemoryRecord(record_id="r8", agent_id="a1", payload={})
    api.store(record, scope="private")

    assert audit_log == [("r8", "private")]


def test_pre_retrieve_hook_blocks(api):
    def deny_all(_query, _scope):
        return None

    api.add_pre_retrieve_hook(deny_all)

    with pytest.raises(PermissionError, match="blocked"):
        api.retrieve(MemoryQuery(agent_id="a1"), scope="private")


def test_pre_delete_hook_blocks(api):
    def deny_delete(_request):
        return None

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
