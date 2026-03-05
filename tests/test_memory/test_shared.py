"""Unit tests for shared memory operations."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from compliancemas.memory.models import MemoryQuery, MemoryRecord, ShareRequest
from compliancemas.memory.shared import SharedMemoryStore


@pytest.fixture
def temp_db():
    """Create a temporary database for testing."""
    with TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        yield db_path


@pytest.fixture
def store(temp_db):
    """Create a SharedMemoryStore instance."""
    store_instance = SharedMemoryStore(temp_db)
    yield store_instance
    # Clean up database connections before temp directory is deleted
    store_instance.close()


def test_store_with_access_scope(store):
    """Test storing a record with access scope."""
    record = MemoryRecord(
        record_id="r1",
        agent_id="a1",
        payload={"data": "test"},
        tags=["test"],
    )

    # Store with role-based access scope
    record_id = store.store(record, access_scope={"roles": ["triage_agent"]})
    assert record_id == "r1"


def test_retrieve_with_access_control(store):
    """Test that access control is enforced on retrieval."""
    record = MemoryRecord(
        record_id="r1",
        agent_id="a1",
        payload={"data": "sensitive"},
        tags=["patient"],
    )

    # Store with limited access
    store.store(record, access_scope={"roles": ["triage_agent"]})

    # Triage agent should have access
    results = store.retrieve(
        MemoryQuery(agent_id="a1"),
        requester_role="triage_agent",
    )
    assert len(results) == 1
    assert results[0].record_id == "r1"

    # Billing agent should NOT have access
    results = store.retrieve(
        MemoryQuery(agent_id="a1"),
        requester_role="billing_agent",
    )
    assert len(results) == 0


def test_retrieve_without_access_control(store):
    """Test retrieval without access control (None role)."""
    record = MemoryRecord(
        record_id="r1",
        agent_id="a1",
        payload={"data": "test"},
    )

    # Store with restricted access
    store.store(record, access_scope={"roles": ["admin"]})

    # When requester_role is None, access control is not applied
    results = store.retrieve(MemoryQuery(agent_id="a1"), requester_role=None)
    assert len(results) == 1


def test_unrestricted_access(store):
    """Test that empty access scope allows unrestricted access."""
    record = MemoryRecord(
        record_id="r1",
        agent_id="a1",
        payload={"data": "public"},
    )

    # Store without access restrictions
    store.store(record, access_scope={})

    # Any role should have access
    results = store.retrieve(
        MemoryQuery(agent_id="a1"),
        requester_role="any_role",
    )
    assert len(results) == 1


def test_multiple_roles_in_scope(store):
    """Test access control with multiple allowed roles."""
    record = MemoryRecord(
        record_id="r1",
        agent_id="a1",
        payload={"data": "test"},
    )

    # Store with multiple allowed roles
    store.store(
        record,
        access_scope={"roles": ["triage_agent", "doctor", "nurse"]},
    )

    # Each allowed role should have access
    for role in ["triage_agent", "doctor", "nurse"]:
        results = store.retrieve(MemoryQuery(agent_id="a1"), requester_role=role)
        assert len(results) == 1

    # Disallowed role should not have access
    results = store.retrieve(
        MemoryQuery(agent_id="a1"),
        requester_role="billing_agent",
    )
    assert len(results) == 0


def test_share_record(store):
    """Test sharing a record from one agent to another."""
    # Store original record
    original_record = MemoryRecord(
        record_id="r1",
        agent_id="intake_agent",
        payload={"patient_name": "John Doe", "urgency": "high"},
        tags=["patient", "triage"],
    )
    store.store(original_record, access_scope={"roles": ["triage_agent"]})

    # Share the record with another agent
    share_request = ShareRequest(
        record_id="r1",
        source_agent_id="intake_agent",
        target_agent_id="triage_agent",
        purpose="triage_assessment",
    )
    success = store.share(share_request)
    assert success is True

    # Target agent should now have access to the shared record
    results = store.retrieve(MemoryQuery(agent_id="triage_agent"))
    assert len(results) == 1
    assert results[0].payload["patient_name"] == "John Doe"
    assert results[0].purpose == "triage_assessment"


def test_share_nonexistent_record(store):
    """Test sharing a record that doesn't exist raises RecordNotFoundError."""
    from compliancemas.memory.exceptions import RecordNotFoundError

    share_request = ShareRequest(
        record_id="nonexistent",
        source_agent_id="a1",
        target_agent_id="a2",
    )
    with pytest.raises(RecordNotFoundError):
        store.share(share_request)


def test_share_preserves_access_scope(store):
    """Test that sharing preserves the original access scope."""
    # Store with restricted access
    record = MemoryRecord(
        record_id="r1",
        agent_id="a1",
        payload={"data": "test"},
    )
    store.store(record, access_scope={"roles": ["doctor"]})

    # Share the record
    share_request = ShareRequest(
        record_id="r1",
        source_agent_id="a1",
        target_agent_id="a2",
    )
    store.share(share_request)

    # Shared record should have the same access restrictions
    results = store.retrieve(
        MemoryQuery(agent_id="a2"),
        requester_role="doctor",
    )
    assert len(results) == 1

    results = store.retrieve(
        MemoryQuery(agent_id="a2"),
        requester_role="nurse",
    )
    assert len(results) == 0


def test_ttl_filtering(store):
    """Test that expired records are filtered out."""
    # Store expired record
    expired_record = MemoryRecord(
        record_id="r1",
        agent_id="a1",
        payload={"data": "expired"},
        expires_at=datetime.now(UTC) - timedelta(hours=1),
    )
    store.store(expired_record, access_scope={"roles": ["admin"]})

    # Store active record
    active_record = MemoryRecord(
        record_id="r2",
        agent_id="a1",
        payload={"data": "active"},
        expires_at=datetime.now(UTC) + timedelta(hours=1),
    )
    store.store(active_record, access_scope={"roles": ["admin"]})

    # Only active record should be retrieved
    results = store.retrieve(
        MemoryQuery(agent_id="a1"),
        requester_role="admin",
    )
    assert len(results) == 1
    assert results[0].record_id == "r2"

    # Include expired records
    results = store.retrieve(
        MemoryQuery(agent_id="a1", include_expired=True),
        requester_role="admin",
    )
    assert len(results) == 2


def test_retrieve_by_tags(store):
    """Test retrieving records by tags."""
    # Store records with different tags
    record1 = MemoryRecord(
        record_id="r1",
        agent_id="a1",
        payload={"x": 1},
        tags=["patient", "demographics"],
    )
    record2 = MemoryRecord(
        record_id="r2",
        agent_id="a1",
        payload={"x": 2},
        tags=["billing"],
    )
    store.store(record1, access_scope={"roles": ["nurse"]})
    store.store(record2, access_scope={"roles": ["nurse"]})

    # Retrieve records with "patient" tag
    results = store.retrieve(
        MemoryQuery(agent_id="a1", tags=["patient"]),
        requester_role="nurse",
    )
    assert len(results) == 1
    assert results[0].record_id == "r1"


def test_agent_isolation(store):
    """Test that agents can only see their own shared records."""
    # Store records for different agents
    record1 = MemoryRecord(record_id="r1", agent_id="a1", payload={"x": 1})
    record2 = MemoryRecord(record_id="r2", agent_id="a2", payload={"x": 2})

    store.store(record1)
    store.store(record2)

    # Each agent sees only their own records
    results = store.retrieve(MemoryQuery(agent_id="a1"))
    assert len(results) == 1
    assert results[0].record_id == "r1"

    results = store.retrieve(MemoryQuery(agent_id="a2"))
    assert len(results) == 1
    assert results[0].record_id == "r2"


def test_pii_metadata(store):
    """Test storing and retrieving PII metadata."""
    record = MemoryRecord(
        record_id="r1",
        agent_id="a1",
        payload={"ssn": "123-45-6789"},
        pii_detected=True,
        pii_types=["SSN"],
    )

    store.store(record, access_scope={"roles": ["admin"]})
    results = store.retrieve(MemoryQuery(agent_id="a1"), requester_role="admin")

    assert len(results) == 1
    assert results[0].pii_detected is True
    assert results[0].pii_types == ["SSN"]
