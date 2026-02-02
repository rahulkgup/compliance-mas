"""Core memory management module."""

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Optional

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from compliance_mas.core.policy import CompliancePolicy


def _utc_now() -> datetime:
    """Return current UTC time."""
    return datetime.now(timezone.utc)


class MemoryEntry(BaseModel):
    """Represents a single memory entry in the system."""

    id: str = Field(..., description="Unique identifier for the memory entry")
    content: str = Field(..., description="The content of the memory")
    timestamp: datetime = Field(default_factory=_utc_now, description="Creation timestamp")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
    compliance_tags: list[str] = Field(
        default_factory=list, description="Compliance tags for this entry"
    )


class ComplianceMemory:
    """Main memory management class with compliance awareness."""

    def __init__(self, policy: Optional["CompliancePolicy"] = None) -> None:
        """
        Initialize the compliance memory system.

        Args:
            policy: Optional compliance policy to apply to memory operations
        """
        from compliance_mas.core.policy import CompliancePolicy

        self.policy = policy or CompliancePolicy()
        self._entries: dict[str, MemoryEntry] = {}

    def add(self, entry: MemoryEntry) -> None:
        """
        Add a memory entry to the system.

        Args:
            entry: The memory entry to add

        Raises:
            ValueError: If the entry violates compliance policies
        """
        if not self.policy.check_compliance(entry):
            raise ValueError("Memory entry violates compliance policy")
        self._entries[entry.id] = entry

    def get(self, entry_id: str) -> Optional[MemoryEntry]:
        """
        Retrieve a memory entry by ID.

        Args:
            entry_id: The ID of the entry to retrieve

        Returns:
            The memory entry if found, None otherwise
        """
        return self._entries.get(entry_id)

    def list(self) -> list[MemoryEntry]:
        """
        List all memory entries.

        Returns:
            List of all memory entries
        """
        return list(self._entries.values())

    def delete(self, entry_id: str) -> bool:
        """
        Delete a memory entry by ID.

        Args:
            entry_id: The ID of the entry to delete

        Returns:
            True if the entry was deleted, False if not found
        """
        if entry_id in self._entries:
            del self._entries[entry_id]
            return True
        return False
