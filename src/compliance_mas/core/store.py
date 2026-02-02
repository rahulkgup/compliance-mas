"""Memory storage backend module."""

from typing import Any, Optional, Protocol


class MemoryStore(Protocol):
    """Protocol for memory storage backends."""

    def save(self, key: str, value: dict[str, Any]) -> None:
        """
        Save a value to the store.

        Args:
            key: The key to store the value under
            value: The value to store
        """
        ...

    def load(self, key: str) -> Optional[dict[str, Any]]:
        """
        Load a value from the store.

        Args:
            key: The key to load

        Returns:
            The stored value if found, None otherwise
        """
        ...

    def delete(self, key: str) -> bool:
        """
        Delete a value from the store.

        Args:
            key: The key to delete

        Returns:
            True if the key was deleted, False if not found
        """
        ...

    def list_keys(self) -> list[str]:
        """
        List all keys in the store.

        Returns:
            List of all keys
        """
        ...


class InMemoryStore:
    """Simple in-memory storage backend."""

    def __init__(self) -> None:
        """Initialize the in-memory store."""
        self._data: dict[str, dict[str, Any]] = {}

    def save(self, key: str, value: dict[str, Any]) -> None:
        """Save a value to the store."""
        self._data[key] = value

    def load(self, key: str) -> Optional[dict[str, Any]]:
        """Load a value from the store."""
        return self._data.get(key)

    def delete(self, key: str) -> bool:
        """Delete a value from the store."""
        if key in self._data:
            del self._data[key]
            return True
        return False

    def list_keys(self) -> list[str]:
        """List all keys in the store."""
        return list(self._data.keys())
