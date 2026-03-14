"""Tests for TTL enforcement and forget_user."""

import sqlite3
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest

from compliancemas.audit.logger import AuditLogger
from compliancemas.compliance.middleware import ComplianceMiddleware
from compliancemas.compliance.pii import PIIScanner
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.hooks import OperationContext
from compliancemas.memory.models import DeleteRequest, MemoryQuery, MemoryRecord
from compliancemas.memory.ttl import TTLEnforcer

# ── Fixtures ─────────────────────────────────────────────────────


@pytest.fixture
def api(tmp_path):
    audit_logger = AuditLogger(tmp_path / "audit.jsonl", tmp_path / "audit.db")
    instance = MemoryAPI(tmp_path / "test.db", audit_logger)
    yield instance, audit_logger
    instance.close()


# ── TTLEnforcer unit tests ────────────────────────────────────────


def test_ttl_check_expired():
    enforcer = TTLEnforcer()
    expired = MemoryRecord(
        record_id="r1",
        agent_id="a1",
        payload={"x": 1},
        expires_at=datetime.now(UTC) - timedelta(days=1),
    )
    assert enforcer.check(expired) is True


def test_ttl_check_not_expired():
    enforcer = TTLEnforcer()
    valid = MemoryRecord(
        record_id="r2",
        agent_id="a1",
        payload={"x": 1},
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )
    assert enforcer.check(valid) is False


def test_ttl_check_no_expiry():
    enforcer = TTLEnforcer()
    record = MemoryRecord(record_id="r3", agent_id="a1", payload={"x": 1})
    assert enforcer.check(record) is False


def test_ttl_filter_expired_removes_expired():
    enforcer = TTLEnforcer()
    expired = MemoryRecord(
        record_id="r1",
        agent_id="a1",
        payload={"x": 1},
        expires_at=datetime.now(UTC) - timedelta(days=1),
    )
    valid = MemoryRecord(
        record_id="r2",
        agent_id="a1",
        payload={"x": 1},
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )
    result = enforcer.filter_expired([expired, valid])
    assert len(result) == 1
    assert result[0].record_id == "r2"


def test_ttl_filter_empty_list():
    enforcer = TTLEnforcer()
    assert enforcer.filter_expired([]) == []


def test_ttl_filter_keeps_no_expiry_records():
    enforcer = TTLEnforcer()
    record = MemoryRecord(record_id="r1", agent_id="a1", payload={"x": 1})
    result = enforcer.filter_expired([record])
    assert len(result) == 1


# ── TTL enforcement end-to-end via MemoryAPI ─────────────────────


def test_ttl_expired_record_not_returned(api):
    instance, _ = api
    record = MemoryRecord(
        record_id="ttl1",
        agent_id="a1",
        payload={"data": "soon gone"},
        expires_at=datetime.now(UTC) - timedelta(seconds=1),
    )
    instance.store(record, scope="private")

    results = instance.retrieve(MemoryQuery(agent_id="a1"), scope="private")
    assert results == []


def test_ttl_valid_record_returned(api):
    instance, _ = api
    record = MemoryRecord(
        record_id="ttl2",
        agent_id="a1",
        payload={"data": "still valid"},
        expires_at=datetime.now(UTC) + timedelta(days=30),
    )
    instance.store(record, scope="private")

    results = instance.retrieve(MemoryQuery(agent_id="a1"), scope="private")
    assert len(results) == 1
    assert results[0].record_id == "ttl2"


def test_ttl_include_expired_flag(api):
    instance, _ = api
    record = MemoryRecord(
        record_id="ttl3",
        agent_id="a1",
        payload={"data": "expired"},
        expires_at=datetime.now(UTC) - timedelta(seconds=1),
    )
    instance.store(record, scope="private")

    results = instance.retrieve(MemoryQuery(agent_id="a1", include_expired=True), scope="private")
    assert len(results) == 1
    assert results[0].record_id == "ttl3"


def test_ttl_shared_expired_not_returned(api):
    instance, _ = api
    record = MemoryRecord(
        record_id="ttl4",
        agent_id="a1",
        payload={"data": "shared expired"},
        expires_at=datetime.now(UTC) - timedelta(seconds=1),
    )
    instance.store(record, scope="shared")

    results = instance.retrieve(MemoryQuery(agent_id="a1"), scope="shared")
    assert results == []


# ── Delete propagation across both stores ─────────────────────────


def test_delete_removes_from_private(api):
    instance, _ = api
    record = MemoryRecord(record_id="del1", agent_id="a1", payload={"x": 1})
    instance.store(record, scope="private")

    ok = instance.delete(DeleteRequest(agent_id="a1", record_id="del1"))
    assert ok is True
    assert instance.retrieve(MemoryQuery(agent_id="a1"), scope="private") == []


def test_delete_removes_from_shared(api):
    instance, _ = api
    record = MemoryRecord(record_id="del2", agent_id="a1", payload={"x": 1})
    instance.store(record, scope="shared")

    ok = instance.delete(DeleteRequest(agent_id="a1", record_id="del2"))
    assert ok is True
    assert instance.retrieve(MemoryQuery(agent_id="a1"), scope="shared") == []


def test_delete_clears_both_stores(api):
    instance, _ = api
    priv = MemoryRecord(record_id="del3", agent_id="a1", payload={"x": 1})
    shared = MemoryRecord(record_id="del3s", agent_id="a1", payload={"x": 1})
    instance.store(priv, scope="private")
    instance.store(shared, scope="shared")

    instance.delete(DeleteRequest(agent_id="a1", record_id="del3"))
    instance.delete(DeleteRequest(agent_id="a1", record_id="del3s"))

    assert instance.retrieve(MemoryQuery(agent_id="a1"), scope="private") == []
    assert instance.retrieve(MemoryQuery(agent_id="a1"), scope="shared") == []


@pytest.mark.parametrize("scope", ["private", "shared"])
def test_delete_removes_user_memory_map_rows(api, scope):
    instance, _ = api
    record_id = f"del_map_{scope}"
    record = MemoryRecord(
        record_id=record_id,
        agent_id="a1",
        payload={"user_id": "u_map", "data": "cleanup check"},
    )
    instance.store(record, scope=scope)

    with sqlite3.connect(instance.db_path) as conn:
        before = conn.execute(
            "SELECT COUNT(*) FROM user_memory_map WHERE record_id = ? AND scope = ?",
            (record_id, scope),
        ).fetchone()[0]
    assert before == 1

    ok = instance.delete(DeleteRequest(agent_id="a1", record_id=record_id))
    assert ok is True

    with sqlite3.connect(instance.db_path) as conn:
        after = conn.execute(
            "SELECT COUNT(*) FROM user_memory_map WHERE record_id = ? AND scope = ?",
            (record_id, scope),
        ).fetchone()[0]
    assert after == 0


# ── forget_user lifecycle ─────────────────────────────────────────


def test_forget_user_deletes_private_records(api):
    instance, audit_logger = api
    record = MemoryRecord(
        record_id="fu1", agent_id="a1", payload={"user_id": "u1", "data": "private data"}
    )
    instance.store(record, scope="private")

    instance.forget_user("u1")

    results = instance.retrieve(MemoryQuery(agent_id="a1"), scope="private")
    assert results == []


def test_forget_user_deletes_shared_records(api):
    instance, audit_logger = api
    record = MemoryRecord(
        record_id="fu2", agent_id="a2", payload={"user_id": "u1", "data": "shared data"}
    )
    instance.store(record, scope="shared")

    instance.forget_user("u1")

    results = instance.retrieve(MemoryQuery(agent_id="a2"), scope="shared")
    assert results == []


def test_forget_user_logs_forget_audit_entries(api):
    instance, audit_logger = api
    record = MemoryRecord(
        record_id="fu3", agent_id="a1", payload={"user_id": "u2", "data": "some data"}
    )
    instance.store(record, scope="private")

    instance.forget_user("u2")

    entries = audit_logger.get_by_action("forget")
    assert len(entries) >= 1
    assert all(e.action == "forget" for e in entries)
    assert any(e.record_id == "fu3" for e in entries)


def test_forget_user_cross_store(api):
    instance, audit_logger = api
    r_priv = MemoryRecord(record_id="fu4", agent_id="a1", payload={"user_id": "u3", "data": "x"})
    r_shared = MemoryRecord(record_id="fu5", agent_id="a2", payload={"user_id": "u3", "data": "y"})
    instance.store(r_priv, scope="private")
    instance.store(r_shared, scope="shared")

    instance.forget_user("u3")

    assert instance.retrieve(MemoryQuery(agent_id="a1"), scope="private") == []
    assert instance.retrieve(MemoryQuery(agent_id="a2"), scope="shared") == []

    forget_entries = audit_logger.get_by_action("forget")
    assert len(forget_entries) >= 2


def test_forget_user_ignores_unrelated_records(api):
    instance, _ = api
    u1_record = MemoryRecord(
        record_id="fu6", agent_id="a1", payload={"user_id": "u_target", "data": "delete me"}
    )
    u2_record = MemoryRecord(
        record_id="fu7", agent_id="a1", payload={"user_id": "u_other", "data": "keep me"}
    )
    instance.store(u1_record, scope="private")
    instance.store(u2_record, scope="private")

    instance.forget_user("u_target")

    results = instance.retrieve(MemoryQuery(agent_id="a1"), scope="private")
    assert len(results) == 1
    assert results[0].record_id == "fu7"


def test_forget_user_no_records_is_noop(api):
    instance, audit_logger = api
    instance.forget_user("nobody")
    entries = audit_logger.get_by_action("forget")
    assert entries == []


def test_forget_user_does_not_delete_reused_record_from_stale_mapping(api):
    instance, _ = api
    stale_user = "u_stale"
    new_user = "u_new"
    reused_record_id = "fu_reused_1"

    with sqlite3.connect(instance.db_path) as conn:
        conn.execute(
            "INSERT INTO user_memory_map (user_id, record_id, scope) VALUES (?, ?, ?)",
            (stale_user, reused_record_id, "private"),
        )
        conn.commit()

    record = MemoryRecord(
        record_id=reused_record_id,
        agent_id="a1",
        payload={"user_id": new_user, "data": "must survive stale mapping"},
    )
    instance.store(record, scope="private")

    instance.forget_user(stale_user)

    results = instance.retrieve(
        MemoryQuery(agent_id="a1", record_id=reused_record_id),
        scope="private",
    )
    assert len(results) == 1
    assert results[0].payload["user_id"] == new_user

    with sqlite3.connect(instance.db_path) as conn:
        stale_rows = conn.execute(
            "SELECT COUNT(*) FROM user_memory_map WHERE user_id = ?",
            (stale_user,),
        ).fetchone()[0]
    assert stale_rows == 0


# ── Stress test ───────────────────────────────────────────────────


def test_stress_100_records(api):
    instance, _ = api
    for i in range(100):
        record = MemoryRecord(
            record_id=f"stress_{i:03d}",
            agent_id="stress_agent",
            payload={"index": i, "data": f"payload_{i}"},
        )
        instance.store(record, scope="private")

    results = instance.retrieve(MemoryQuery(agent_id="stress_agent"), scope="private")
    assert len(results) == 100

    for i in range(100):
        instance.delete(DeleteRequest(agent_id="stress_agent", record_id=f"stress_{i:03d}"))

    results = instance.retrieve(MemoryQuery(agent_id="stress_agent"), scope="private")
    assert results == []


def test_record_user_map_exception_swallowed(api):
    """api.py 78-79: sqlite error inside _record_user_map is silently swallowed."""
    instance, audit_logger = api
    record = MemoryRecord(record_id="ex1", agent_id="a1", payload={"user_id": "u1", "data": "x"})

    with (
        patch("compliancemas.memory.api.sqlite3.connect", side_effect=Exception("db error")),
        patch.object(audit_logger, "log") as mock_log,
    ):
        result = instance._record_user_map(record, "private")

    assert result is None  # no exception propagated
    mock_log.assert_called_once()  # ensures AuditEntry was created and sent to logger


@pytest.fixture
def mw_setup(tmp_path):
    audit_logger = AuditLogger(tmp_path / "audit.jsonl", tmp_path / "audit.db")
    memory_api = MemoryAPI(tmp_path / "mw.db", audit_logger)
    middleware = ComplianceMiddleware(PIIScanner(), audit_logger)
    middleware.register(memory_api)
    yield memory_api, middleware
    memory_api.close()


def test_rbac_empty_scope_unrestricted(mw_setup):
    """middleware.py 124: empty access_scope → unrestricted pass in _pre_retrieve."""
    memory_api, middleware = mw_setup
    record = MemoryRecord(record_id="rbac1", agent_id="owner", payload={"x": 1})
    memory_api.store(record, scope="shared", access={})

    # Call _pre_retrieve directly: actor != owner, empty scope → line 124 pass
    ctx = OperationContext(
        operation="retrieve",
        agent_id="other",
        scope="shared",
        query=MemoryQuery(agent_id="other", record_id="rbac1"),
    )
    result = middleware._pre_retrieve(ctx)
    assert result.decision == "allowed"


def test_rbac_actor_in_allowed_agents(mw_setup):
    """middleware.py 126: actor explicitly listed in allowed_agents → pass."""
    memory_api, middleware = mw_setup
    record = MemoryRecord(record_id="rbac2", agent_id="owner", payload={"x": 1})
    memory_api.store(record, scope="shared", access={"agents": ["requester"]})

    # Call _pre_retrieve directly: requester IS in allowed_agents → line 126 pass
    ctx = OperationContext(
        operation="retrieve",
        agent_id="requester",
        scope="shared",
        query=MemoryQuery(agent_id="requester", record_id="rbac2"),
    )
    result = middleware._pre_retrieve(ctx)
    assert result.decision == "allowed"


def test_pre_retrieve_sqlite_exception_swallowed():
    """middleware.py 129-130: sqlite OperationalError is caught by except Exception: pass."""
    from pathlib import Path
    from unittest.mock import MagicMock

    middleware = ComplianceMiddleware(PIIScanner(), MagicMock())
    mock_api = MagicMock()
    # Non-existent parent directory forces sqlite3 to raise OperationalError
    mock_api.db_path = Path("/definitely/nonexistent/dir/db.sqlite")
    middleware.memory_api = mock_api

    ctx = OperationContext(
        operation="retrieve",
        agent_id="actor",
        scope="shared",
        query=MemoryQuery(agent_id="actor", record_id="r1"),
    )
    result = middleware._pre_retrieve(ctx)
    assert result.decision == "allowed"
