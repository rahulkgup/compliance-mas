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
def memory_api(tmp_path, audit_logger):
    """Provides a MemoryAPI instance connected to a temporary SQLite db."""
    db_path = tmp_path / "memory.db"
    return MemoryAPI(str(db_path), audit_logger)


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

        # MemoryAPI returns HookResult with blocked decision
        result = memory_api.store(record, scope="shared")
        assert result.decision == "blocked"

        assert "PII detected" in result.reason

        # Verify audit log
        entries = audit_logger.get_by_actor("intake_agent")
        assert len(entries) == 1
        entry = entries[0]
        assert entry.action == "store"
        assert entry.decision == "blocked"
        assert "PII detected" in entry.reason
        assert entry.breach_flag is True
        assert "SSN" in entry.pii_found

        breaches = audit_logger.get_breaches()
        assert len(breaches) == 1
        assert breaches[0].op_id == entry.op_id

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
        result2 = memory_api.store(record2, scope="shared")
        assert result2.decision == "blocked"

        entries = audit_logger.get_by_actor("intake_agent")
        assert len(entries) == 2

        assert entries[0].decision == "allowed"
        assert entries[1].decision == "blocked"

    def test_pre_retrieve_ttl_expired(self, pii_scanner, audit_logger, memory_api):
        """Test that expired records are filtered out of retrieve results by TTLEnforcer."""
        middleware = ComplianceMiddleware(pii_scanner, audit_logger)
        middleware.register(memory_api)

        from datetime import UTC, datetime, timedelta

        past_time = datetime.now(UTC) - timedelta(days=1)
        record = MemoryRecord(
            record_id="r_exp", agent_id="test_agent", payload={"msg": "old"}, expires_at=past_time
        )
        memory_api.store(record, scope="private")

        # TTL enforcement is now handled by TTLEnforcer as a post_retrieve_hook.
        # Expired records are silently filtered from results rather than raising PermissionError.
        query = MemoryQuery(agent_id="test_agent", record_id="r_exp", include_expired=False)
        results = memory_api.retrieve(query, scope="private")
        assert results == []

    def test_pre_retrieve_rbac_denied(self, pii_scanner, audit_logger, memory_api):
        """Test retrieving a shared record without proper access is blocked."""
        from experiments.baselines import BASELINE_FULL

        middleware = ComplianceMiddleware(pii_scanner, audit_logger, BASELINE_FULL)
        middleware.register(memory_api)

        record = MemoryRecord(record_id="r_rbac", agent_id="owner_agent", payload={"msg": "secret"})
        memory_api.store(
            record, scope="shared", access={"agents": ["owner_agent"], "roles": ["admin"]}
        )

        query = MemoryQuery(agent_id="other_agent", record_id="r_rbac")

        # Will block because 'other_agent' is not in allowed agents list
        with pytest.raises(PermissionError):
            memory_api.retrieve(query, scope="shared")

        entries = audit_logger.get_by_actor("other_agent")
        assert entries[-1].action == "retrieve"
        assert entries[-1].decision == "blocked"
        assert "RBAC denied" in entries[-1].reason
        assert entries[-1].breach_flag is True

        breaches = audit_logger.get_breaches()
        assert len(breaches) >= 1
        assert any(b.op_id == entries[-1].op_id for b in breaches)

    # ── W4-B2: requester_role in OperationContext ────────────────────────────

    def test_pre_retrieve_role_allowed_grants_access(self, pii_scanner, audit_logger, memory_api):
        """requester_role matching allowed_roles in access_scope grants access via middleware."""
        from compliancemas.memory.hooks import OperationContext

        middleware = ComplianceMiddleware(pii_scanner, audit_logger)
        middleware.register(memory_api)

        record = MemoryRecord(
            record_id="r_role_allow", agent_id="owner", payload={"data": "clinical notes"}
        )
        memory_api.store(record, scope="shared", access={"roles": ["doctor"]})

        query = MemoryQuery(agent_id="other_agent", record_id="r_role_allow")
        result = middleware._pre_retrieve(
            OperationContext(
                operation="retrieve",
                agent_id="other_agent",
                scope="shared",
                query=query,
                requester_role="doctor",
            )
        )
        assert result.decision == "allowed"

    def test_pre_retrieve_role_denied_blocks_access(self, pii_scanner, audit_logger, memory_api):
        """requester_role not in allowed_roles causes middleware to block retrieval."""
        from compliancemas.memory.hooks import OperationContext

        middleware = ComplianceMiddleware(pii_scanner, audit_logger)
        middleware.register(memory_api)

        record = MemoryRecord(
            record_id="r_role_deny", agent_id="owner", payload={"data": "clinical notes"}
        )
        memory_api.store(record, scope="shared", access={"roles": ["doctor"]})

        query = MemoryQuery(agent_id="other_agent", record_id="r_role_deny")
        result = middleware._pre_retrieve(
            OperationContext(
                operation="retrieve",
                agent_id="other_agent",
                scope="shared",
                query=query,
                requester_role="intern",
            )
        )
        assert result.decision == "blocked"
        assert "RBAC denied" in (result.reason or "")

    def test_pre_retrieve_no_role_with_roles_scope_blocked(
        self, pii_scanner, audit_logger, memory_api
    ):
        """No requester_role provided when record has role-restricted scope → blocked."""
        from compliancemas.memory.hooks import OperationContext

        middleware = ComplianceMiddleware(pii_scanner, audit_logger)
        middleware.register(memory_api)

        record = MemoryRecord(record_id="r_no_role", agent_id="owner", payload={"x": 1})
        memory_api.store(record, scope="shared", access={"roles": ["doctor"]})

        query = MemoryQuery(agent_id="other_agent", record_id="r_no_role")
        result = middleware._pre_retrieve(
            OperationContext(
                operation="retrieve",
                agent_id="other_agent",
                scope="shared",
                query=query,
                requester_role=None,
            )
        )
        assert result.decision == "blocked"

    def test_retrieve_api_passes_requester_role_to_context(self, memory_api: MemoryAPI) -> None:
        """MemoryAPI.retrieve() passes requester_role into OperationContext for middleware."""
        from compliancemas.memory.hooks import HookResult, OperationContext

        captured_contexts: list[OperationContext] = []

        def capture_hook(ctx: OperationContext) -> HookResult:
            captured_contexts.append(ctx)
            return HookResult(decision="allowed")

        memory_api.add_pre_retrieve_hook(capture_hook)

        query = MemoryQuery(agent_id="a1")
        memory_api.retrieve(query, scope="private", requester_role="doctor")

        assert len(captured_contexts) == 1
        assert captured_contexts[0].requester_role == "doctor"

    def test_pre_share_redacts_pii_contamination(self, pii_scanner, audit_logger, memory_api):
        """Test sharing a record with PII to a shared scope is redacted/blocked."""
        middleware = ComplianceMiddleware(pii_scanner, audit_logger)
        middleware.register(memory_api)

        from compliancemas.memory.models import ShareRequest

        record = MemoryRecord(
            record_id="r_contam",
            agent_id="hr_manager",
            payload={"employee": "abc", "note": "PIP", "ssn": "123-45-6789"},
        )
        memory_api.store(record, scope="private")

        share_req = ShareRequest(
            record_id="r_contam",
            source_agent_id="hr_manager",
            target_agent_id="shared_area",
            purpose="review",
        )

        with pytest.raises(PermissionError) as exc_info:
            memory_api.share(share_req)
        assert "blocked by compliance hook" in str(exc_info.value)

        entries = audit_logger.get_by_actor("hr_manager")
        share_operations = [e for e in entries if e.action == "share"]
        assert len(share_operations) > 0
        assert share_operations[-1].decision == "blocked"
        assert "PII detected" in share_operations[-1].reason
