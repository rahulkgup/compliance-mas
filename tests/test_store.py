"""Tests for memory store functionality."""

from compliance_mas.core.store import InMemoryStore


def test_in_memory_store_save_and_load() -> None:
    """Test saving and loading data."""
    store = InMemoryStore()
    data = {"key": "value", "number": 42}

    store.save("test-key", data)
    loaded = store.load("test-key")

    assert loaded is not None
    assert loaded == data


def test_in_memory_store_load_nonexistent() -> None:
    """Test loading nonexistent key."""
    store = InMemoryStore()
    loaded = store.load("nonexistent")
    assert loaded is None


def test_in_memory_store_delete() -> None:
    """Test deleting data."""
    store = InMemoryStore()
    store.save("test-key", {"data": "value"})

    deleted = store.delete("test-key")
    assert deleted is True
    assert store.load("test-key") is None


def test_in_memory_store_delete_nonexistent() -> None:
    """Test deleting nonexistent key."""
    store = InMemoryStore()
    deleted = store.delete("nonexistent")
    assert deleted is False


def test_in_memory_store_list_keys() -> None:
    """Test listing all keys."""
    store = InMemoryStore()
    store.save("key1", {"data": "value1"})
    store.save("key2", {"data": "value2"})
    store.save("key3", {"data": "value3"})

    keys = store.list_keys()
    assert len(keys) == 3
    assert "key1" in keys
    assert "key2" in keys
    assert "key3" in keys


def test_in_memory_store_overwrite() -> None:
    """Test overwriting existing data."""
    store = InMemoryStore()
    store.save("test-key", {"version": 1})
    store.save("test-key", {"version": 2})

    loaded = store.load("test-key")
    assert loaded is not None
    assert loaded["version"] == 2
