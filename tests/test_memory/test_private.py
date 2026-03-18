"""Unit tests for private memory operations."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from compliancemas.memory.models import DeleteRequest, MemoryQuery, MemoryRecord
from compliancemas.memory.private import PrivateMemoryStore


@pytest.fixture
def temp_db():
    """Create a temporary database for testing."""
    with TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        yield db_path


@pytest.fixture
def store(temp_db):
    """Create a PrivateMemoryStore instance."""
    store_instance = PrivateMemoryStore(temp_db)
    yield store_instance
    # Clean up database connections before temp directory is deleted
    store_instance.close()


def test_store_and_retrieve(store):
    """Test storing and retrieving a memory record."""
    record = MemoryRecord(
        record_id="r1",
        agent_id="a1",
        payload={"x": 1, "name": "test"},
        tags=["test"],
    )

    # Store the record
    record_id = store.store(record)
    assert record_id == "r1"

    # Retrieve the record
    results = store.retrieve(MemoryQuery(agent_id="a1"))
    assert len(results) == 1
    assert results[0].record_id == "r1"
    assert results[0].payload == {"x": 1, "name": "test"}
    assert results[0].tags == ["test"]


def test_agent_isolation(store):
    """Test that agents cannot see each other's memory."""
    # Store record for agent a1
    record1 = MemoryRecord(
        record_id="r1",
        agent_id="a1",
        payload={"data": "agent1_data"},
    )
    store.store(record1)

    # Store record for agent a2
    record2 = MemoryRecord(
        record_id="r2",
        agent_id="a2",
        payload={"data": "agent2_data"},
    )
    store.store(record2)

    # Agent a1 can only see their own record
    results = store.retrieve(MemoryQuery(agent_id="a1"))
    assert len(results) == 1
    assert results[0].record_id == "r1"

    # Agent a2 can only see their own record
    results = store.retrieve(MemoryQuery(agent_id="a2"))
    assert len(results) == 1
    assert results[0].record_id == "r2"


def test_retrieve_by_record_id(store):
    """Test retrieving a specific record by ID."""
    # Store multiple records
    record1 = MemoryRecord(record_id="r1", agent_id="a1", payload={"x": 1})
    record2 = MemoryRecord(record_id="r2", agent_id="a1", payload={"x": 2})
    store.store(record1)
    store.store(record2)

    # Retrieve specific record
    results = store.retrieve(MemoryQuery(agent_id="a1", record_id="r1"))
    assert len(results) == 1
    assert results[0].record_id == "r1"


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
    store.store(record1)
    store.store(record2)

    # Retrieve records with "patient" tag
    results = store.retrieve(MemoryQuery(agent_id="a1", tags=["patient"]))
    assert len(results) == 1
    assert results[0].record_id == "r1"

    # Retrieve records with "billing" tag
    results = store.retrieve(MemoryQuery(agent_id="a1", tags=["billing"]))
    assert len(results) == 1
    assert results[0].record_id == "r2"


def test_ttl_filtering(store):
    """Test that expired records are filtered out."""
    # Store expired record
    expired_record = MemoryRecord(
        record_id="r1",
        agent_id="a1",
        payload={"data": "stale"},
        expires_at=datetime.now(UTC) - timedelta(hours=1),
    )
    store.store(expired_record)

    # Store active record
    active_record = MemoryRecord(
        record_id="r2",
        agent_id="a1",
        payload={"data": "fresh"},
        expires_at=datetime.now(UTC) + timedelta(hours=1),
    )
    store.store(active_record)

    # By default, expired records are filtered out
    results = store.retrieve(MemoryQuery(agent_id="a1"))
    assert len(results) == 1
    assert results[0].record_id == "r2"

    # Include expired records
    results = store.retrieve(MemoryQuery(agent_id="a1", include_expired=True))
    assert len(results) == 2

    # search() also excludes expired records
    results = store.search("a1", "data")
    assert len(results) == 1
    assert results[0].record_id == "r2"


def test_delete_specific_record(store):
    """Test deleting a specific record."""
    # Store records
    record1 = MemoryRecord(record_id="r1", agent_id="a1", payload={"x": 1})
    record2 = MemoryRecord(record_id="r2", agent_id="a1", payload={"x": 2})
    store.store(record1)
    store.store(record2)

    # Delete specific record
    success = store.delete(DeleteRequest(agent_id="a1", record_id="r1"))
    assert success is True

    # Verify deletion
    results = store.retrieve(MemoryQuery(agent_id="a1"))
    assert len(results) == 1
    assert results[0].record_id == "r2"


def test_delete_all_for_agent(store):
    """Test deleting all records for an agent."""
    # Store records for multiple agents
    record1 = MemoryRecord(record_id="r1", agent_id="a1", payload={"x": 1})
    record2 = MemoryRecord(record_id="r2", agent_id="a1", payload={"x": 2})
    record3 = MemoryRecord(record_id="r3", agent_id="a2", payload={"x": 3})
    store.store(record1)
    store.store(record2)
    store.store(record3)

    # Delete all records for agent a1
    success = store.delete(DeleteRequest(agent_id="a1"))
    assert success is True

    # Verify deletion
    results = store.retrieve(MemoryQuery(agent_id="a1"))
    assert len(results) == 0

    # Agent a2's records should be unaffected
    results = store.retrieve(MemoryQuery(agent_id="a2"))
    assert len(results) == 1


def test_delete_by_user_id(store):
    """Test GDPR-style deletion by user_id."""
    # Store records with user information
    record1 = MemoryRecord(
        record_id="r1",
        agent_id="a1",
        payload={"user_id": "user123", "name": "John"},
    )
    record2 = MemoryRecord(
        record_id="r2",
        agent_id="a1",
        payload={"user_id": "user456", "name": "Jane"},
    )
    store.store(record1)
    store.store(record2)

    # Delete records containing user123
    success = store.delete(DeleteRequest(agent_id="a1", user_id="user123"))
    assert success is True

    # Verify deletion
    results = store.retrieve(MemoryQuery(agent_id="a1"))
    assert len(results) == 1
    assert results[0].payload["user_id"] == "user456"


def test_search(store):
    """Test searching memory records."""
    # Store records with different content
    record1 = MemoryRecord(
        record_id="r1",
        agent_id="a1",
        payload={"name": "John Doe", "diagnosis": "flu"},
        tags=["patient"],
    )
    record2 = MemoryRecord(
        record_id="r2",
        agent_id="a1",
        payload={"name": "Jane Smith", "diagnosis": "cold"},
        tags=["patient"],
    )
    store.store(record1)
    store.store(record2)

    # Search for "John"
    results = store.search("a1", "John")
    assert len(results) == 1
    assert results[0].record_id == "r1"

    # Search for "patient" tag
    results = store.search("a1", "patient")
    assert len(results) == 2


def test_search_agent_isolation(store):
    """Test that search respects agent isolation."""
    # Store records for different agents
    record1 = MemoryRecord(
        record_id="r1",
        agent_id="a1",
        payload={"keyword": "secret"},
    )
    record2 = MemoryRecord(
        record_id="r2",
        agent_id="a2",
        payload={"keyword": "secret"},
    )
    store.store(record1)
    store.store(record2)

    # Agent a1 can only search their own records
    results = store.search("a1", "secret")
    assert len(results) == 1
    assert results[0].record_id == "r1"

    # Agent a2 can only search their own records
    results = store.search("a2", "secret")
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

    store.store(record)
    results = store.retrieve(MemoryQuery(agent_id="a1"))

    assert len(results) == 1
    assert results[0].pii_detected is True
    assert results[0].pii_types == ["SSN"]


def test_purpose_field(store):
    """Test storing and retrieving the purpose field."""
    record = MemoryRecord(
        record_id="r1",
        agent_id="a1",
        payload={"data": "test"},
        purpose="patient_intake",
    )

    store.store(record)
    results = store.retrieve(MemoryQuery(agent_id="a1"))

    assert len(results) == 1
    assert results[0].purpose == "patient_intake"
