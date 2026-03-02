from compliancemas.audit.logger import AuditLogger
from compliancemas.audit.models import AuditEntry


def test_acceptance_flow(tmp_path):
    audit_path = tmp_path / "audit.jsonl"
    db_path = tmp_path / "audit.db"

    logger = AuditLogger(audit_path, db_path)

    logger.log(
        AuditEntry(
            op_id="op1",
            timestamp="2026-01-01T00:00:00",
            actor="intake_agent",
            action="store",
            scope="shared",
            decision="blocked",
            reason="PII detected",
            pii_found=[],
        )
    )

    logger.log(
        AuditEntry(
            op_id="op2",
            timestamp="2026-01-01T00:01:00",
            actor="triage_agent",
            action="retrieve",
            scope="shared",
            decision="allowed",
            pii_found=[],
        )
    )
    # Query via SQLite
    blocked = logger.get_by_decision("blocked")
    assert len(blocked) == 1
    assert blocked[0].actor == "intake_agent"

    counts = logger.count_by_decision()
    assert counts == {"blocked": 1, "allowed": 1}
