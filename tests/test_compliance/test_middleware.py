"""Tests for ComplianceMiddleware."""

import pytest

from compliancemas.audit.logger import AuditLogger
from compliancemas.compliance.middleware import ComplianceMiddleware
from compliancemas.compliance.pii import PIIScanner
from compliancemas.db.connection import build_shared_memory_uri
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.hooks import OperationContext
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

    def test_middleware_loads_yaml_policies_on_init(self, pii_scanner, audit_logger):
        """ComplianceMiddleware loads domain YAML policies when policy_dir is provided."""
        from pathlib import Path

        policy_dir = Path("src/compliancemas/config/policies")
        mw = ComplianceMiddleware(pii_scanner, audit_logger, policy_dir=policy_dir)
        assert "healthcare" in mw._policies
        assert "physician_agent" in mw._policies["healthcare"]
        assert "retention" not in mw._policies

    def test_middleware_blocks_role_not_in_yaml_policy(self, pii_scanner, audit_logger, memory_api):
        """A role absent from all YAML policies is blocked on shared retrieve."""
        from pathlib import Path

        policy_dir = Path("src/compliancemas/config/policies")
        middleware = ComplianceMiddleware(pii_scanner, audit_logger, policy_dir=policy_dir)
        middleware.register(memory_api)

        record = MemoryRecord(
            record_id="rbac_yaml_r1",
            agent_id="owner",
            payload={"info": "confidential"},
        )
        memory_api.store(record, scope="shared", access={"roles": ["physician_agent"]})

        # Requester is a different agent trying to read the owner's record
        query = MemoryQuery(agent_id="other_agent", record_id="rbac_yaml_r1")
        with pytest.raises(PermissionError):
            memory_api.retrieve(query, scope="shared", requester_role="intern")

    def test_middleware_allows_role_in_yaml_policy_and_access_scope(
        self, pii_scanner, audit_logger, memory_api
    ):
        """physician_agent in both access_scope and YAML policy gets decision='allowed'."""
        from pathlib import Path

        from compliancemas.memory.hooks import OperationContext

        policy_dir = Path("src/compliancemas/config/policies")
        middleware = ComplianceMiddleware(pii_scanner, audit_logger, policy_dir=policy_dir)
        middleware.register(memory_api)

        record = MemoryRecord(
            record_id="rbac_yaml_r2",
            agent_id="owner",
            payload={"data": "visit notes"},
        )
        memory_api.store(record, scope="shared", access={"roles": ["physician_agent"]})

        # Test the hook decision directly (consistent with existing role tests)
        query = MemoryQuery(agent_id="other_agent", record_id="rbac_yaml_r2")
        result = middleware._pre_retrieve(
            OperationContext(
                operation="retrieve",
                agent_id="other_agent",
                scope="shared",
                query=query,
                requester_role="physician_agent",
            )
        )
        assert result.decision == "allowed"

    def test_retrieve_blocked_when_purpose_not_allowed(self, pii_scanner, audit_logger, memory_api):
        """Retrieval is blocked when stated purpose is not in record's allowed_purposes."""
        middleware = ComplianceMiddleware(pii_scanner, audit_logger)
        middleware.register(memory_api)

        record = MemoryRecord(
            record_id="purpose_r1",
            agent_id="agent_a",
            payload={"data": "patient history"},
            allowed_purposes=["treatment"],
        )
        memory_api.store(record, scope="private")

        query = MemoryQuery(agent_id="agent_a", record_id="purpose_r1")
        with pytest.raises(PermissionError):
            memory_api.retrieve(query, scope="private", purpose="billing")

    def test_retrieve_allowed_when_purpose_matches(self, pii_scanner, audit_logger, memory_api):
        """Retrieval succeeds when stated purpose matches allowed_purposes."""
        middleware = ComplianceMiddleware(pii_scanner, audit_logger)
        middleware.register(memory_api)

        record = MemoryRecord(
            record_id="purpose_r2",
            agent_id="agent_a",
            payload={"data": "patient history"},
            allowed_purposes=["treatment"],
        )
        memory_api.store(record, scope="private")

        query = MemoryQuery(agent_id="agent_a", record_id="purpose_r2")
        records = memory_api.retrieve(query, scope="private", purpose="treatment")
        assert len(records) == 1

    def test_retrieve_allowed_when_no_purpose_constraint(
        self, pii_scanner, audit_logger, memory_api
    ):
        """Records with no allowed_purposes are not restricted by purpose."""
        middleware = ComplianceMiddleware(pii_scanner, audit_logger)
        middleware.register(memory_api)

        record = MemoryRecord(
            record_id="purpose_r3",
            agent_id="agent_a",
            payload={"data": "open notes"},
        )
        memory_api.store(record, scope="private")

        query = MemoryQuery(agent_id="agent_a", record_id="purpose_r3")
        records = memory_api.retrieve(query, scope="private", purpose="any_purpose")
        assert len(records) == 1

    def test_allowed_purposes_round_trip(self, memory_api):
        """allowed_purposes is persisted to SQLite and returns correctly on retrieve."""
        record = MemoryRecord(
            record_id="purpose_rt",
            agent_id="agent_a",
            payload={"info": "test"},
            allowed_purposes=["treatment", "research"],
        )
        memory_api.store(record, scope="private")
        query = MemoryQuery(agent_id="agent_a", record_id="purpose_rt")
        records = memory_api.retrieve(query, scope="private")
        assert records[0].allowed_purposes == ["treatment", "research"]

    def test_store_allowed_for_normal_payload(self, pii_scanner, audit_logger, memory_api):
        """Payloads well below threshold are stored without issue."""
        middleware = ComplianceMiddleware(pii_scanner, audit_logger)
        middleware.register(memory_api)

        record = MemoryRecord(
            record_id="dm_r1",
            agent_id="agent_a",
            payload={"note": "small payload"},
        )
        result = memory_api.store(record, scope="private")
        assert result == "dm_r1"

    def test_store_blocked_for_oversized_payload(self, pii_scanner, audit_logger, memory_api):
        """Payload exceeding 2× threshold (20 000 bytes) is blocked."""
        middleware = ComplianceMiddleware(pii_scanner, audit_logger)
        middleware.register(memory_api)

        big_data = "x" * 21000
        record = MemoryRecord(
            record_id="dm_r2",
            agent_id="agent_a",
            payload={"data": big_data},
        )
        result = memory_api.store(record, scope="private")
        assert hasattr(result, "decision")
        assert result.decision == "blocked"
        assert "data_minimization" in result.reason

    def test_store_warns_for_large_payload(self, pii_scanner, audit_logger, memory_api, caplog):
        """Payload between 10000 and 20000 is stored but a warning is logged."""
        import logging

        middleware = ComplianceMiddleware(pii_scanner, audit_logger)
        middleware.register(memory_api)

        medium_data = "x" * 11000
        record = MemoryRecord(
            record_id="dm_r3",
            agent_id="agent_a",
            payload={"data": medium_data},
        )
        with caplog.at_level(logging.WARNING, logger="compliancemas.compliance.middleware"):
            result = memory_api.store(record, scope="private")

        assert result == "dm_r3"
        assert any("data_minimization_warning" in msg for msg in caplog.messages)

    def test_pre_retrieve_uses_shared_memory_uri_connections(self, tmp_path, pii_scanner):
        """Named in-memory SQLite URIs should stay readable inside middleware hooks."""
        audit_logger = AuditLogger(tmp_path / "audit.jsonl", tmp_path / "audit.db")
        memory_api = MemoryAPI(build_shared_memory_uri("middleware_pre_retrieve"), audit_logger)
        middleware = ComplianceMiddleware(pii_scanner, audit_logger)
        middleware.register(memory_api)

        record = MemoryRecord(
            record_id="shared_uri_r1",
            agent_id="owner",
            payload={"data": "visible"},
        )
        memory_api.store(record, scope="private")

        result = middleware._pre_retrieve(
            OperationContext(
                operation="retrieve",
                agent_id="owner",
                scope="private",
                query=MemoryQuery(agent_id="owner", record_id="shared_uri_r1"),
            )
        )

        assert result.decision == "allowed"
        memory_api.close()
