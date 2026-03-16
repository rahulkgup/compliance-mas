import tempfile
from pathlib import Path

import pytest

from compliancemas.audit.logger import AuditLogger
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.models import MemoryRecord


@pytest.fixture
def temp_db():
    with tempfile.TemporaryDirectory() as temp_dir:
        yield Path(temp_dir) / "test.db"

@pytest.fixture
def temp_log():
    with tempfile.TemporaryDirectory() as temp_dir:
        yield Path(temp_dir) / "audit.jsonl"

def test_export_user_functionality(temp_db, temp_log):
    audit_logger = AuditLogger(temp_log, temp_db)
    api = MemoryAPI(temp_db, audit_logger)

    # Store records for user_123 across 2 agents
    rec1 = MemoryRecord(
        record_id="rec1",
        agent_id="agent1",
        payload={"user_id": "user_123", "data": "A"}
    )
    rec2 = MemoryRecord(
        record_id="rec2",
        agent_id="agent1",
        payload={"user_id": "user_123", "data": "B"}
    )
    rec3 = MemoryRecord(
        record_id="rec3",
        agent_id="agent2",
        payload={"user_id": "user_123", "data": "C"}
    )

    # Store other user record
    rec4 = MemoryRecord(
        record_id="rec4",
        agent_id="agent2",
        payload={"user_id": "user_999", "data": "D"}
    )

    api.store(rec1, scope="private")
    api.store(rec2, scope="shared")
    api.store(rec3, scope="private")
    api.store(rec4, scope="private")

    # Export for user_123 should return rec1, rec2, and rec3
    records = api.export_user("user_123")
    assert len(records) == 3

    exported_ids = [r.record_id for r in records]
    assert "rec1" in exported_ids
    assert "rec2" in exported_ids
    assert "rec3" in exported_ids
    assert "rec4" not in exported_ids

    # Verify Audit entry
    entries = audit_logger.read_entries()
    export_entries = [e for e in entries if e.action == "export"]
    assert len(export_entries) == 1
    assert export_entries[0].decision == "allowed"
