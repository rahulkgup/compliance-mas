"""Memory API facade for ComplianceMAS.
Provides a unified interface that routes operations to the correct
underlying store (private or shared) based on scope.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from .models import DeleteRequest, MemoryQuery, MemoryRecord, ShareRequest
from .private import PrivateMemoryStore
from .shared import SharedMemoryStore


class MemoryAPI:
    """Unified memory API that wraps private and shared memory stores.

    Routes operations to the correct store based on scope parameter
    and provides hooks for compliance middleware.
    """

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self._private = PrivateMemoryStore(self.db_path)
        self._shared = SharedMemoryStore(self.db_path)
        self._pre_store_hooks: list[Callable[[MemoryRecord, str], MemoryRecord | None]] = []
        self._post_store_hooks: list[Callable[[MemoryRecord, str], None]] = []
        self._pre_retrieve_hooks: list[Callable[[MemoryQuery, str], MemoryQuery | None]] = []
        self._pre_delete_hooks: list[Callable[[DeleteRequest], DeleteRequest | None]] = []
        self._pre_share_hooks: list[Callable[[ShareRequest], ShareRequest | None]] = []

    def close(self) -> None:
        """Close underlying store connections."""
        self._private.close()
        self._shared.close()

    # ── Hook registration ────────────────────────────────────────────

    def add_pre_store_hook(self, hook: Callable[[MemoryRecord, str], MemoryRecord | None]) -> None:
        """Register a hook called before storing a record.

        The hook receives (record, scope) and should return the
        (possibly modified) record, or None to block the store.
        """
        self._pre_store_hooks.append(hook)

    def add_post_store_hook(self, hook: Callable[[MemoryRecord, str], None]) -> None:
        """Register a hook called after a record is successfully stored."""
        self._post_store_hooks.append(hook)

    def add_pre_retrieve_hook(self, hook: Callable[[MemoryQuery, str], MemoryQuery | None]) -> None:
        """Register a hook called before retrieving records.

        The hook receives (query, scope) and should return the
        (possibly modified) query, or None to block the retrieval.
        """
        self._pre_retrieve_hooks.append(hook)

    def add_pre_delete_hook(self, hook: Callable[[DeleteRequest], DeleteRequest | None]) -> None:
        """Register a hook called before deleting records.

        Return None to block the deletion.
        """
        self._pre_delete_hooks.append(hook)

    def add_pre_share_hook(self, hook: Callable[[ShareRequest], ShareRequest | None]) -> None:
        """Register a hook called before sharing records.

        Return None to block the sharing.
        """
        self._pre_share_hooks.append(hook)

    # ── Core operations ──────────────────────────────────────────────

    def store(
        self,
        record: MemoryRecord,
        scope: str = "private",
        access: dict[str, Any] | None = None,
    ) -> str:
        """Store a memory record in the specified scope.

        Args:
            record: The memory record to store.
            scope: 'private' or 'shared'.
            access: Access control rules (only used for shared scope).

        Returns:
            The record_id of the stored record.

        Raises:
            ValueError: If scope is not 'private' or 'shared'.
        """
        if scope not in ("private", "shared"):
            raise ValueError(f"Invalid scope: {scope!r}. Must be 'private' or 'shared'.")

        # Run pre-store hooks
        for hook in self._pre_store_hooks:
            result = hook(record, scope)
            if result is None:
                raise PermissionError("Store blocked by compliance hook.")
            record = result

        # Route to correct store
        if scope == "private":
            record_id = self._private.store(record)
        else:
            record_id = self._shared.store(record, access_scope=access)

        # Run post-store hooks
        for hook in self._post_store_hooks:
            hook(record, scope)

        return record_id

    def retrieve(
        self,
        query: MemoryQuery,
        scope: str = "private",
        requester_role: str | None = None,
        requester_id: str | None = None,
    ) -> list[MemoryRecord]:
        """Retrieve memory records from the specified scope.

        Args:
            query: Query parameters for filtering records.
            scope: 'private' or 'shared'.
            requester_role: Role for access control (shared scope only).
            requester_id: Agent ID of the requester (enables owner bypass in shared scope).

        Returns:
            List of matching memory records.

        Raises:
            ValueError: If scope is not 'private' or 'shared'.
        """
        if scope not in ("private", "shared"):
            raise ValueError(f"Invalid scope: {scope!r}. Must be 'private' or 'shared'.")

        # Run pre-retrieve hooks
        for hook in self._pre_retrieve_hooks:
            result = hook(query, scope)
            if result is None:
                raise PermissionError("Retrieve blocked by compliance hook.")
            query = result

        if scope == "private":
            return self._private.retrieve(query)
        else:
            return self._shared.retrieve(query, requester_role=requester_role, requester_id=requester_id)

    def share(self, request: ShareRequest) -> bool:
        """Share a memory record between agents via the shared store.

        Args:
            request: Share request with source, target, and record details.

        Returns:
            True if sharing was successful, False otherwise.
        """
        # Run pre-share hooks
        for hook in self._pre_share_hooks:
            result = hook(request)
            if result is None:
                raise PermissionError("Share blocked by compliance hook.")
            request = result

        return self._shared.share(request)

    def delete(self, request: DeleteRequest) -> bool:
        """Delete memory records from both stores.

        Args:
            request: Delete request specifying what to delete.

        Returns:
            True if deletion was successful in at least one store.
        """
        # Run pre-delete hooks
        for hook in self._pre_delete_hooks:
            result = hook(request)
            if result is None:
                raise PermissionError("Delete blocked by compliance hook.")
            request = result

        private_ok = self._private.delete(request)
        shared_ok = self._shared.delete(request)
        return private_ok or shared_ok

    def search(
        self,
        agent_id: str,
        query: str,
        scope: str = "private",
        requester_role: str | None = None,
        requester_id: str | None = None,
    ) -> list[MemoryRecord]:
        """Search memory records by text query.

        Args:
            agent_id: The agent ID to filter records.
            query: The search query string.
            scope: 'private' or 'shared'.
            requester_role: Role for access control (shared scope only).
            requester_id: Agent ID of the requester (enables owner bypass in shared scope).

        Returns:
            List of matching memory records.

        Raises:
            ValueError: If scope is not 'private' or 'shared'.
        """
        if scope not in ("private", "shared"):
            raise ValueError(f"Invalid scope: {scope!r}. Must be 'private' or 'shared'.")

        if scope == "private":
            return self._private.search(agent_id, query)
        else:
            return self._shared.search(agent_id, query, requester_role=requester_role, requester_id=requester_id)
