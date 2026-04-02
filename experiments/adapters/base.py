"""Abstract adapter interface for external memory systems."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from compliancemas.memory.models import DeleteRequest, MemoryQuery, MemoryRecord, ShareRequest


class BaseMemoryAdapter(ABC):
    """Minimal interface external adapters must expose to match MemoryAPI usage."""

    @abstractmethod
    def store(
        self,
        record: MemoryRecord,
        scope: str = "private",
        access: dict[str, Any] | None = None,
    ) -> str:
        """Store a record and return its record identifier."""

    @abstractmethod
    def retrieve(
        self,
        query: MemoryQuery,
        scope: str = "private",
        requester_role: str | None = None,
        requester_id: str | None = None,
        purpose: str | None = None,
    ) -> list[MemoryRecord]:
        """Retrieve records matching the query."""

    @abstractmethod
    def share(self, request: ShareRequest) -> bool:
        """Share a record into the adapter's shared-memory representation."""

    @abstractmethod
    def delete(self, request: DeleteRequest) -> bool:
        """Delete records matching the request."""

    @abstractmethod
    def forget_user(self, user_id: str) -> None:
        """Delete all records associated with a user identifier."""

    @abstractmethod
    def close(self) -> None:
        """Release any adapter resources."""
