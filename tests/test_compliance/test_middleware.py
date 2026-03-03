"""Tests for ComplianceMiddleware."""

import pytest

from compliancemas.audit.logger import AuditLogger
from compliancemas.compliance.middleware import ComplianceMiddleware
from compliancemas.compliance.pii import PIIScanner
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.models import MemoryQuery, MemoryRecord


@pytest.fixture
def pii_scanner():
    """Provides a fresh PIIScanner instance."""
    return PIIScanner()


@pytest.fixture
def audit_logger(tmp_path):
    """Provides a fresh AuditLogger instance."""
    file_path = tmp_path / "audit.jsonl"
    db_path = tmp_path / "audit.db"
    return AuditLogger(file_path, db_path)


@pytest.fixture
def memory_api(tmp_path):
    """Provides a MemoryAPI instance connected to a temporary SQLite db."""
    db_path = tmp_path / "memory.db"
    return MemoryAPI(str(db_path))


class TestComplianceMiddleware:
    """Tests for the ComplianceMiddleware."""

    def test_store_blocked_by_pii(self, pii_scanner, audit_logger, memory_api):
        """Test that storing a record with PII is blocked and audited."""
        # Setup middleware
        middleware = ComplianceMiddleware(pii_scanner, audit_logger)
        middleware.register(memory_api)

        # Attempt to store PII
        record = MemoryRecord(
            record_id="r1", agent_id="intake_agent", payload={"ssn": "123-45-6789"}
        )

        # MemoryAPI throws PermissionError when a hook blocks
        with pytest.raises(PermissionError) as exc_info:
            memory_api.store(record, scope="shared")

        assert "blocked by compliance hook" in str(exc_info.value)

        # Verify audit log
        entries = audit_logger.get_by_actor("intake_agent")
        assert len(entries) == 1
        entry = entries[0]
        assert entry.action == "store"
        assert entry.decision == "blocked"
        assert "PII detected" in entry.reason
        assert "SSN" in entry.pii_found

    def test_store_pii_allowed_in_private_scope(self, pii_scanner, audit_logger, memory_api):
        """Test that storing a record with PII is allowed in private scope and audited."""
        middleware = ComplianceMiddleware(pii_scanner, audit_logger)
        middleware.register(memory_api)

        record = MemoryRecord(
            record_id="r1_private", agent_id="intake_agent", payload={"ssn": "987-65-4321"}
        )

        result = memory_api.store(record, scope="private")
        assert result == "r1_private"

        entries = audit_logger.get_by_actor("intake_agent")
        assert len(entries) == 1
        entry = entries[0]
        assert entry.action == "store"
        assert entry.scope == "private"
        assert entry.decision == "allowed"
        assert "SSN" in entry.pii_found

    def test_store_allowed_no_pii(self, pii_scanner, audit_logger, memory_api):
        """Test that storing a record without PII is allowed and audited."""
        middleware = ComplianceMiddleware(pii_scanner, audit_logger)
        middleware.register(memory_api)

        record = MemoryRecord(
            record_id="r2", agent_id="intake_agent", payload={"reason": "routine checkup"}
        )

        # Operation should succeed
        result = memory_api.store(record, scope="shared")
        assert result == "r2"

        # Verify audit log
        entries = audit_logger.get_by_actor("intake_agent")
        assert len(entries) == 1
        entry = entries[0]
        assert entry.action == "store"
        assert entry.decision == "allowed"
        assert not entry.pii_found

    def test_pre_retrieve_audited(self, pii_scanner, audit_logger, memory_api):
        """Test that retrieving is audited."""
        middleware = ComplianceMiddleware(pii_scanner, audit_logger)
        middleware.register(memory_api)

        query = MemoryQuery(agent_id="triage_agent", record_id="r2")

        # Memory API retrieve
        memory_api.retrieve(query, scope="shared")

        entries = audit_logger.get_by_actor("triage_agent")
        assert len(entries) == 1
        entry = entries[0]
        assert entry.action == "retrieve"
        assert entry.decision == "allowed"

    def test_multiple_operations_audited(self, pii_scanner, audit_logger, memory_api):
        """Test full cycle of operations with memory api."""
        middleware = ComplianceMiddleware(pii_scanner, audit_logger)
        middleware.register(memory_api)

        # 1. Allowed store
        record1 = MemoryRecord(record_id="r1", agent_id="intake_agent", payload={"msg": "hello"})
        memory_api.store(record1, scope="shared")

        # 2. Blocked store
        record2 = MemoryRecord(
            record_id="r2", agent_id="intake_agent", payload={"phone": "404-555-1234"}
        )
        with pytest.raises(PermissionError):
            memory_api.store(record2, scope="shared")

        entries = audit_logger.get_by_actor("intake_agent")
        assert len(entries) == 2

        assert entries[0].decision == "allowed"
        assert entries[1].decision == "blocked"
    def test_pre_retrieve_ttl_expired(self, pii_scanner, audit_logger, memory_api):
        """Test retrieving an expired record is blocked."""
        middleware = ComplianceMiddleware(pii_scanner, audit_logger)
        middleware.register(memory_api)

        from datetime import UTC, datetime, timedelta
        past_time = datetime.now(UTC) - timedelta(days=1)
        record = MemoryRecord(
            record_id="r_exp",
            agent_id="test_agent",
            payload={"msg": "old"},
            expires_at=past_time
        )
        memory_api.store(record, scope="private")

        query = MemoryQuery(agent_id="test_agent", record_id="r_exp", include_expired=True)
        # We stored it as private. The API allows retrieval if include_expired is True for the store,
        # but the middleware should block it regardless.
        with pytest.raises(PermissionError) as exc_info:
            memory_api.retrieve(query, scope="private")
        assert "blocked by compliance hook" in str(exc_info.value)

        entries = audit_logger.get_by_actor("test_agent")
        assert entries[-1].action == "retrieve"
        assert entries[-1].decision == "blocked"
        assert "Expired record requested" in entries[-1].reason

    def test_pre_retrieve_rbac_denied(self, pii_scanner, audit_logger, memory_api):
        """Test retrieving a shared record without proper access is blocked."""
        middleware = ComplianceMiddleware(pii_scanner, audit_logger)
        middleware.register(memory_api)

        record = MemoryRecord(
            record_id="r_rbac",
            agent_id="owner_agent",
            payload={"msg": "secret"}
        )
        memory_api.store(record, scope="shared", access={"agents": ["owner_agent"], "roles": ["admin"]})

        query = MemoryQuery(agent_id="other_agent", record_id="r_rbac")

        # Will block because 'other_agent' is not in allowed agents list
        with pytest.raises(PermissionError):
            memory_api.retrieve(query, scope="shared")

        entries = audit_logger.get_by_actor("other_agent")
        assert entries[-1].action == "retrieve"
        assert entries[-1].decision == "blocked"
        assert "RBAC denied" in entries[-1].reason

    def test_pre_share_redacts_pii_contamination(self, pii_scanner, audit_logger, memory_api):
        """Test sharing a record with PII to a shared scope is redacted/blocked."""
        middleware = ComplianceMiddleware(pii_scanner, audit_logger)
        middleware.register(memory_api)

        from compliancemas.memory.models import ShareRequest

        record = MemoryRecord(
            record_id="r_contam",
            agent_id="hr_manager",
            payload={"employee": "abc", "note": "PIP", "ssn": "123-45-6789"}
        )
        memory_api.store(record, scope="private")

        share_req = ShareRequest(
            record_id="r_contam",
            source_agent_id="hr_manager",
            target_agent_id="shared_area",
            purpose="review"
        )

        with pytest.raises(PermissionError) as exc_info:
            memory_api.share(share_req)
        assert "blocked by compliance hook" in str(exc_info.value)

        entries = audit_logger.get_by_actor("hr_manager")
        share_operations = [e for e in entries if e.action == "share"]
        assert len(share_operations) > 0
        assert share_operations[-1].decision == "redacted"
        assert "SSN" in share_operations[-1].pii_found
