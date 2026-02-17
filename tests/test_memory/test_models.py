"""Unit tests for memory model validation."""

from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from compliancemas.memory.models import (
    DeleteRequest,
    MemoryQuery,
    MemoryRecord,
    ShareRequest,
)

# --- MemoryRecord ---


class TestMemoryRecord:
    def test_minimal_creation(self):
        """Create a MemoryRecord with only the required fields."""
        record = MemoryRecord(
            record_id="r001",
            agent_id="intake_agent",
            payload={"patient_name": "John Doe"},
        )
        assert record.record_id == "r001"
        assert record.agent_id == "intake_agent"
        assert record.payload == {"patient_name": "John Doe"}

    def test_defaults(self):
        """Verify all optional fields fall back to their expected defaults."""
        record = MemoryRecord(
            record_id="r001",
            agent_id="intake_agent",
            payload={"x": 1},
        )
        assert record.tags == []
        assert record.purpose is None
        assert record.pii_detected is False
        assert record.pii_types == []
        assert isinstance(record.created_at, datetime)
        assert record.expires_at is None

    def test_full_creation(self):
        """Create a MemoryRecord with every field explicitly set."""
        expires = datetime(2026, 12, 31)
        record = MemoryRecord(
            record_id="r002",
            agent_id="triage_agent",
            payload={"symptoms": "headache"},
            tags=["patient", "symptoms"],
            purpose="triage assessment",
            pii_detected=True,
            pii_types=["NAME", "SSN"],
            expires_at=expires,
        )
        assert record.tags == ["patient", "symptoms"]
        assert record.purpose == "triage assessment"
        assert record.pii_detected is True
        assert record.pii_types == ["NAME", "SSN"]
        assert record.expires_at == expires

    def test_missing_required_record_id(self):
        """Reject creation when record_id is missing."""
        with pytest.raises(ValidationError):
            MemoryRecord(agent_id="a1", payload={"x": 1})

    def test_missing_required_agent_id(self):
        """Reject creation when agent_id is missing."""
        with pytest.raises(ValidationError):
            MemoryRecord(record_id="r1", payload={"x": 1})

    def test_missing_required_payload(self):
        """Reject creation when payload is missing."""
        with pytest.raises(ValidationError):
            MemoryRecord(record_id="r1", agent_id="a1")

    def test_payload_accepts_nested_dict(self):
        """Accept deeply nested dicts as valid payload."""
        record = MemoryRecord(
            record_id="r1",
            agent_id="a1",
            payload={"nested": {"deep": {"value": 42}}},
        )
        assert record.payload["nested"]["deep"]["value"] == 42

    def test_payload_rejects_non_dict(self):
        """Reject a non-dict value for payload."""
        with pytest.raises(ValidationError):
            MemoryRecord(record_id="r1", agent_id="a1", payload="not a dict")

    def test_created_at_auto_set(self):
        """Verify created_at is automatically set to approximately now."""
        before = datetime.now(UTC)
        record = MemoryRecord(record_id="r1", agent_id="a1", payload={"x": 1})
        after = datetime.now(UTC)
        assert before <= record.created_at <= after

    def test_created_at_can_be_overridden(self):
        """Allow callers to supply a custom created_at timestamp."""
        ts = datetime(2025, 1, 1, 12, 0, 0)
        record = MemoryRecord(
            record_id="r1", agent_id="a1", payload={"x": 1}, created_at=ts
        )
        assert record.created_at == ts

    def test_expires_at_accepts_future_datetime(self):
        """Accept a future datetime for the TTL expiry field."""
        future = datetime.now(UTC) + timedelta(days=90)
        record = MemoryRecord(
            record_id="r1", agent_id="a1", payload={"x": 1}, expires_at=future
        )
        assert record.expires_at == future

    def test_serialization_roundtrip(self):
        """Dump to dict and reconstruct without data loss."""
        record = MemoryRecord(
            record_id="r1",
            agent_id="a1",
            payload={"key": "value"},
            tags=["t1"],
            pii_detected=True,
            pii_types=["EMAIL"],
        )
        data = record.model_dump()
        restored = MemoryRecord(**data)
        assert restored == record


# --- MemoryQuery ---


class TestMemoryQuery:
    def test_minimal_creation(self):
        """Create a query with only the required agent_id."""
        query = MemoryQuery(agent_id="a1")
        assert query.agent_id == "a1"
        assert query.record_id is None
        assert query.tags is None
        assert query.include_expired is False

    def test_with_record_id(self):
        """Query targeting a specific record by ID."""
        query = MemoryQuery(agent_id="a1", record_id="r001")
        assert query.record_id == "r001"

    def test_with_tags(self):
        """Query filtering by multiple tags."""
        query = MemoryQuery(agent_id="a1", tags=["patient", "demographics"])
        assert query.tags == ["patient", "demographics"]

    def test_include_expired(self):
        """Opt in to retrieving expired records."""
        query = MemoryQuery(agent_id="a1", include_expired=True)
        assert query.include_expired is True

    def test_missing_required_agent_id(self):
        """Reject creation when agent_id is missing."""
        with pytest.raises(ValidationError):
            MemoryQuery()

    def test_full_query(self):
        """Create a query with all fields populated."""
        query = MemoryQuery(
            agent_id="a1",
            record_id="r1",
            tags=["tag1"],
            include_expired=True,
        )
        assert query.agent_id == "a1"
        assert query.record_id == "r1"
        assert query.tags == ["tag1"]
        assert query.include_expired is True


# --- ShareRequest ---


class TestShareRequest:
    def test_minimal_creation(self):
        """Create a share request with only the required fields."""
        req = ShareRequest(
            record_id="r1",
            source_agent_id="agent_a",
            target_agent_id="agent_b",
        )
        assert req.record_id == "r1"
        assert req.source_agent_id == "agent_a"
        assert req.target_agent_id == "agent_b"
        assert req.purpose is None

    def test_with_purpose(self):
        """Attach a purpose string to the share request."""
        req = ShareRequest(
            record_id="r1",
            source_agent_id="agent_a",
            target_agent_id="agent_b",
            purpose="triage handoff",
        )
        assert req.purpose == "triage handoff"

    def test_missing_record_id(self):
        """Reject creation when record_id is missing."""
        with pytest.raises(ValidationError):
            ShareRequest(source_agent_id="a", target_agent_id="b")

    def test_missing_source_agent_id(self):
        """Reject creation when source_agent_id is missing."""
        with pytest.raises(ValidationError):
            ShareRequest(record_id="r1", target_agent_id="b")

    def test_missing_target_agent_id(self):
        """Reject creation when target_agent_id is missing."""
        with pytest.raises(ValidationError):
            ShareRequest(record_id="r1", source_agent_id="a")


# --- DeleteRequest ---


class TestDeleteRequest:
    def test_minimal_creation(self):
        """Create a delete request with only the required agent_id."""
        req = DeleteRequest(agent_id="a1")
        assert req.agent_id == "a1"
        assert req.record_id is None
        assert req.user_id is None

    def test_delete_specific_record(self):
        """Target a single record for deletion by record_id."""
        req = DeleteRequest(agent_id="a1", record_id="r1")
        assert req.record_id == "r1"

    def test_delete_by_user_id(self):
        """Target all records for a specific user (forget-user flow)."""
        req = DeleteRequest(agent_id="a1", user_id="user_42")
        assert req.user_id == "user_42"

    def test_delete_all_for_agent(self):
        """Omitting record_id and user_id means delete all for the agent."""
        req = DeleteRequest(agent_id="a1")
        assert req.record_id is None
        assert req.user_id is None

    def test_missing_agent_id(self):
        """Reject creation when agent_id is missing."""
        with pytest.raises(ValidationError):
            DeleteRequest()

    def test_full_delete_request(self):
        """Create a delete request with all fields populated."""
        req = DeleteRequest(agent_id="a1", record_id="r1", user_id="u1")
        assert req.agent_id == "a1"
        assert req.record_id == "r1"
        assert req.user_id == "u1"
