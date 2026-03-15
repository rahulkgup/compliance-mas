import logging

from compliancemas.audit.logger import AuditLogger
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.models import MemoryRecord


def test_exception_swallowing_logs_warning(caplog, tmp_path):
    # Setup standard components with a bad DB path
    bad_db_path = tmp_path / "non_existent_dir" / "bad.db"
    good_db_path = tmp_path / "good.db"
    dummy_log = tmp_path / "audit.jsonl"

    # Ensure AuditLogger initializes successfully
    audit_logger = AuditLogger(dummy_log, good_db_path)

    # We will instantiate API, but then monkey-patch its db_path to something that causes error
    api = MemoryAPI(good_db_path, audit_logger)
    api.db_path = bad_db_path

    record = MemoryRecord(
        agent_id="agent1",
        record_id="rec1",
        payload={"data": "test", "user_id": "u1"},
    )

    with caplog.at_level(logging.WARNING):
        # Triggers sqlite3.OperationalError: unable to open database file
        api._record_user_map(record, "private")

    assert "user_memory_map" in caplog.text or len(caplog.records) > 0
    assert "Database error in _record_user_map:" in caplog.text
