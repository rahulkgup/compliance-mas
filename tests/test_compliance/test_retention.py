from datetime import UTC, datetime, timedelta

from compliancemas.compliance.retention import RetentionEnforcer, RetentionPolicy
from compliancemas.memory.models import MemoryRecord


def test_retention_enforcer_allowed():
    policies = [
        RetentionPolicy(
            domain="finance", record_type="financial_transaction", max_retention_days=10
        )
    ]
    enforcer = RetentionEnforcer(policies)

    # 5 days old
    record = MemoryRecord(
        record_id="rec_1",
        agent_id="agent_1",
        payload={"record_type": "financial_transaction"},
        created_at=datetime.now(UTC) - timedelta(days=5),
    )

    # Allowed
    assert enforcer.check_retention(record, "finance") is True


def test_retention_enforcer_blocked():
    policies = [
        RetentionPolicy(
            domain="finance", record_type="financial_transaction", max_retention_days=10
        )
    ]
    enforcer = RetentionEnforcer(policies)

    # 15 days old, policy is 10 days
    record = MemoryRecord(
        record_id="rec_2",
        agent_id="agent_1",
        payload={"record_type": "financial_transaction"},
        created_at=datetime.now(UTC) - timedelta(days=15),
    )

    # Blocked
    assert enforcer.check_retention(record, "finance") is False


def test_retention_enforcer_unmatched_type():
    policies = [
        RetentionPolicy(
            domain="finance", record_type="financial_transaction", max_retention_days=10
        )
    ]
    enforcer = RetentionEnforcer(policies)

    # 15 days old
    record = MemoryRecord(
        record_id="rec_3",
        agent_id="agent_1",
        payload={"record_type": "patient_record"},
        created_at=datetime.now(UTC) - timedelta(days=15),
    )

    # Allowed because there's no policy for patient_record in finance domain
    assert enforcer.check_retention(record, "finance") is True
