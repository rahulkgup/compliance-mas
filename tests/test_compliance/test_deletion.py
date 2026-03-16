import tempfile
from pathlib import Path

import pytest

from compliancemas.audit.logger import AuditLogger
from compliancemas.compliance.middleware import ComplianceMiddleware
from compliancemas.compliance.pii import PIIScanner
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.models import DeleteRequest, MemoryRecord, ShareRequest


@pytest.fixture
def temp_db():
    with tempfile.TemporaryDirectory() as temp_dir:
        yield Path(temp_dir) / "test.db"


@pytest.fixture
def temp_log():
    with tempfile.TemporaryDirectory() as temp_dir:
        yield Path(temp_dir) / "audit.jsonl"


def test_deletion_propagation_via_middleware(temp_db, temp_log):
    audit_logger = AuditLogger(temp_log, temp_db)
    api = MemoryAPI(temp_db, audit_logger)
    middleware = ComplianceMiddleware(PIIScanner(), audit_logger)
    middleware.register(api)

    # 1. Store record in private and shared scopes
    record = MemoryRecord(record_id="base_rec", agent_id="agent_a", payload={"secret": "data"})
    api.store(record, scope="private")
    api.store(record, scope="shared")

    # 2. Share with agent_b
    api.share(
        ShareRequest(record_id="base_rec", source_agent_id="agent_a", target_agent_id="agent_b")
    )

    # Verify shared copy exists
    assert middleware.deletion_propagator is not None
    assert middleware.deletion_propagator.verify_complete("base_rec") is False

    # 3. Delete the base record
    api.delete(DeleteRequest(agent_id="agent_a", record_id="base_rec"))

    # Verify deletion propagated and both copies are gone
    assert middleware.deletion_propagator.verify_complete("base_rec") is True

    # Verify audit log contains deletion propagation event
    entries = audit_logger.read_entries()
    prop_entries = [
        e for e in entries if getattr(e, "reason", "") and "deletion_propagated" in (e.reason or "")
    ]
    assert len(prop_entries) > 0
