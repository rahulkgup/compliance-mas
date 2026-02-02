"""Tests for core memory functionality."""

import pytest

from compliance_mas.core.memory import ComplianceMemory, MemoryEntry
from compliance_mas.core.policy import CompliancePolicy


def test_memory_entry_creation() -> None:
    """Test creating a memory entry."""
    entry = MemoryEntry(id="test-1", content="Test content", compliance_tags=["public", "general"])
    assert entry.id == "test-1"
    assert entry.content == "Test content"
    assert entry.compliance_tags == ["public", "general"]


def test_compliance_memory_add_and_get() -> None:
    """Test adding and retrieving memory entries."""
    memory = ComplianceMemory()
    entry = MemoryEntry(id="test-1", content="Test content")

    memory.add(entry)
    retrieved = memory.get("test-1")

    assert retrieved is not None
    assert retrieved.id == "test-1"
    assert retrieved.content == "Test content"


def test_compliance_memory_list() -> None:
    """Test listing all memory entries."""
    memory = ComplianceMemory()
    entry1 = MemoryEntry(id="test-1", content="Content 1")
    entry2 = MemoryEntry(id="test-2", content="Content 2")

    memory.add(entry1)
    memory.add(entry2)

    entries = memory.list()
    assert len(entries) == 2
    assert any(e.id == "test-1" for e in entries)
    assert any(e.id == "test-2" for e in entries)


def test_compliance_memory_delete() -> None:
    """Test deleting memory entries."""
    memory = ComplianceMemory()
    entry = MemoryEntry(id="test-1", content="Test content")

    memory.add(entry)
    assert memory.get("test-1") is not None

    deleted = memory.delete("test-1")
    assert deleted is True
    assert memory.get("test-1") is None


def test_compliance_memory_delete_nonexistent() -> None:
    """Test deleting a nonexistent entry."""
    memory = ComplianceMemory()
    deleted = memory.delete("nonexistent")
    assert deleted is False


def test_policy_validation_with_required_tags() -> None:
    """Test policy validation with required tags."""
    policy = CompliancePolicy(required_tags={"public", "reviewed"})
    memory = ComplianceMemory(policy=policy)

    # Entry without required tags should fail
    entry_invalid = MemoryEntry(id="test-1", content="Test", compliance_tags=["public"])
    with pytest.raises(ValueError, match="violates compliance policy"):
        memory.add(entry_invalid)

    # Entry with required tags should succeed
    entry_valid = MemoryEntry(id="test-2", content="Test", compliance_tags=["public", "reviewed"])
    memory.add(entry_valid)
    assert memory.get("test-2") is not None


def test_policy_validation_with_blocked_patterns() -> None:
    """Test policy validation with blocked patterns."""
    policy = CompliancePolicy(blocked_patterns=["password", "secret"])
    memory = ComplianceMemory(policy=policy)

    # Entry with blocked pattern should fail
    entry_invalid = MemoryEntry(id="test-1", content="My password is 12345")
    with pytest.raises(ValueError, match="violates compliance policy"):
        memory.add(entry_invalid)

    # Entry without blocked pattern should succeed
    entry_valid = MemoryEntry(id="test-2", content="This is safe content")
    memory.add(entry_valid)
    assert memory.get("test-2") is not None
