"""Unit tests for audit models."""

from datetime import datetime

import pytest
from pydantic import ValidationError

from compliancemas.audit.models import AuditEntry


class TestAuditEntry:
    """Test the AuditEntry model."""

    def test_create_minimal_entry(self):
        """Test creating an AuditEntry with only required fields."""
        entry = AuditEntry(
            op_id="op001",
            timestamp=datetime(2026, 2, 12, 10, 30, 0),
            actor="agent_a",
            action="store",
            scope="private",
            decision="allowed",
        )
        assert entry.op_id == "op001"
        assert entry.actor == "agent_a"
        assert entry.action == "store"
        assert entry.decision == "allowed"

    def test_create_full_entry(self):
        """Test creating an AuditEntry with all fields."""
        entry = AuditEntry(
            op_id="op002",
            timestamp=datetime(2026, 2, 12, 10, 30, 0),
            actor="agent_b",
            action="retrieve",
            scope="shared",
            record_id="rec_123",
            target_agent="agent_a",
            decision="blocked",
            reason="RBAC violation",
            pii_found=["SSN", "EMAIL"],
            prev_hash="hash_prev",
            curr_hash="hash_curr",
        )
        assert entry.record_id == "rec_123"
        assert entry.target_agent == "agent_a"
        assert entry.reason == "RBAC violation"
        assert entry.pii_found == ["SSN", "EMAIL"]
        assert entry.prev_hash == "hash_prev"
        assert entry.curr_hash == "hash_curr"

    def test_default_values(self):
        """Test that optional fields have correct default values."""
        entry = AuditEntry(
            op_id="op003",
            timestamp=datetime(2026, 2, 12, 10, 30, 0),
            actor="system",
            action="delete",
            scope="private",
            decision="allowed",
        )
        assert entry.record_id is None
        assert entry.target_agent is None
        assert entry.reason is None
        assert entry.pii_found == []
        assert entry.prev_hash == ""
        assert entry.curr_hash == ""

    def test_required_fields_missing(self):
        """Test that missing required fields raises validation error."""
        with pytest.raises(ValidationError):
            # Missing 'op_id'
            AuditEntry(
                timestamp=datetime(2026, 2, 12, 10, 30, 0),
                actor="agent_a",
                action="share",
                scope="shared",
                decision="allowed",
            )

    def test_to_dict(self):
        """Test model can be converted to dictionary."""
        entry = AuditEntry(
            op_id="op005",
            timestamp=datetime(2026, 2, 12, 10, 30, 0),
            actor="agent_c",
            action="forget",
            scope="private",
            decision="redacted",
        )
        data = entry.model_dump()
        assert isinstance(data, dict)
        assert data["op_id"] == "op005"
        assert data["actor"] == "agent_c"

    def test_to_json(self):
        """Test model can be serialized to JSON."""
        entry = AuditEntry(
            op_id="op006",
            timestamp=datetime(2026, 2, 12, 10, 30, 0),
            actor="agent_d",
            action="store",
            scope="shared",
            decision="allowed",
            pii_found=["PHONE"],
        )
        json_str = entry.model_dump_json()
        assert isinstance(json_str, str)
        assert "op006" in json_str
        assert "agent_d" in json_str
        assert "PHONE" in json_str

    def test_from_dict(self):
        """Test creating model from dictionary."""
        data = {
            "op_id": "op007",
            "timestamp": "2026-02-12T10:30:00",
            "actor": "agent_e",
            "action": "retrieve",
            "scope": "private",
            "decision": "allowed",
        }
        entry = AuditEntry(**data)
        assert entry.op_id == "op007"
        assert entry.actor == "agent_e"

    def test_valid_actions(self):
        """Test that various valid actions work."""
        valid_actions = ["store", "retrieve", "share", "delete", "forget"]
        for action in valid_actions:
            entry = AuditEntry(
                op_id=f"op_{action}",
                timestamp=datetime(2026, 2, 12, 10, 30, 0),
                actor="agent_test",
                action=action,
                scope="private",
                decision="allowed",
            )
            assert entry.action == action

    def test_valid_scopes(self):
        """Test that valid scopes work."""
        for scope in ["private", "shared"]:
            entry = AuditEntry(
                op_id=f"op_{scope}",
                timestamp=datetime(2026, 2, 12, 10, 30, 0),
                actor="agent_test",
                action="store",
                scope=scope,
                decision="allowed",
            )
            assert entry.scope == scope

    def test_valid_decisions(self):
        """Test that valid decisions work."""
        for decision in ["allowed", "blocked", "redacted"]:
            entry = AuditEntry(
                op_id=f"op_{decision}",
                timestamp=datetime(2026, 2, 12, 10, 30, 0),
                actor="agent_test",
                action="store",
                scope="private",
                decision=decision,
            )
            assert entry.decision == decision

    def test_pii_found_list(self):
        """Test that pii_found accepts multiple items."""
        entry = AuditEntry(
            op_id="op008",
            timestamp=datetime(2026, 2, 12, 10, 30, 0),
            actor="agent_f",
            action="store",
            scope="private",
            decision="blocked",
            pii_found=["SSN", "EMAIL", "PHONE", "MRN"],
        )
        assert len(entry.pii_found) == 4
        assert "SSN" in entry.pii_found
