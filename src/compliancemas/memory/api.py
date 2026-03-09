"""Memory API facade for ComplianceMAS.
Provides a unified interface that routes operations to the correct
underlying store (private or shared) based on scope.
"""

import sqlite3
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from compliancemas.audit.logger import AuditLogger
from compliancemas.audit.models import AuditEntry
from compliancemas.db.schema import USER_MEMORY_MAP_TABLE

from .hooks import HookResult, OperationContext
from .models import DeleteRequest, MemoryQuery, MemoryRecord, ShareRequest
from .private import PrivateMemoryStore
from .shared import SharedMemoryStore
from .ttl import TTLEnforcer


class MemoryAPI:
    """Unified memory API that wraps private and shared memory stores.

    Routes operations to the correct store based on scope parameter
    and provides hooks for compliance middleware.
    """

    def __init__(self, db_path: str | Path, audit_logger: AuditLogger):
        """Initialize the MemoryAPI.

        Args:
            db_path: Path to the SQLite database file.
            audit_logger: AuditLogger instance. Every operation (including blocked
                          ones) is automatically written to the audit chain.
        """
        self.db_path = Path(db_path)
        self._private = PrivateMemoryStore(self.db_path)
        self._shared = SharedMemoryStore(self.db_path)
        self._pre_store_hooks: list[Callable[[OperationContext], HookResult]] = []
        self._pre_retrieve_hooks: list[Callable[[OperationContext], HookResult]] = []
        self._pre_delete_hooks: list[Callable[[OperationContext], HookResult]] = []
        self._post_retrieve_hooks: list[
            Callable[[OperationContext, list[MemoryRecord]], list[MemoryRecord]]
        ] = []
        self._pre_share_hooks: list[Callable[[OperationContext], HookResult]] = []
        self._post_operation_hooks: list[Callable[[OperationContext, HookResult], None]] = []
        self._wire_audit_logger(audit_logger)
        self._ttl_enforcer = TTLEnforcer()
        self.add_post_retrieve_hook(self._ttl_enforcer.filter_hook)
        self._audit_logger = audit_logger
        self._init_user_memory_map()

    def close(self) -> None:
        """Close underlying store connections."""
        self._private.close()
        self._shared.close()

    def _init_user_memory_map(self) -> None:
        """Ensure the user_memory_map table exists in the database."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(USER_MEMORY_MAP_TABLE)
            conn.commit()

    def _record_user_map(self, record: MemoryRecord, scope: str) -> None:
        """Write (user_id, record_id, scope) to user_memory_map if payload contains user_id."""
        user_id = record.payload.get("user_id")
        if not isinstance(user_id, str) or not user_id:
            return
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    "INSERT OR IGNORE INTO user_memory_map (user_id, record_id, scope) VALUES (?, ?, ?)",
                    (user_id, record.record_id, scope),
                )
                conn.commit()
        except Exception:
            pass

    def _wire_audit_logger(self, logger: AuditLogger) -> None:
        """Register the AuditLogger as a built-in post-operation hook."""

        def audit_hook(ctx: OperationContext, result: HookResult) -> None:
            entry = AuditEntry(
                op_id=str(uuid.uuid4()),
                actor=ctx.agent_id,
                action=ctx.operation,
                scope=ctx.scope,
                record_id=ctx.record.record_id if ctx.record else None,
                decision=result.decision,
                reason=result.reason,
            )
            logger.log(entry)

        self._post_operation_hooks.append(audit_hook)

    # ── Hook registration ────────────────────────────────────────────

    def add_pre_store_hook(self, hook: Callable[[OperationContext], HookResult]) -> None:
        """Register a hook called before storing a record.

        The hook receives an OperationContext and should return a HookResult.
        A decision of 'blocked' stops the store and returns the HookResult to the caller.
        A decision of 'redacted' uses modified_record in place of the original.
        """
        self._pre_store_hooks.append(hook)

    def add_pre_retrieve_hook(self, hook: Callable[[OperationContext], HookResult]) -> None:
        """Register a hook called before retrieving records.

        A decision of 'blocked' raises PermissionError.
        """
        self._pre_retrieve_hooks.append(hook)

    def add_pre_delete_hook(self, hook: Callable[[OperationContext], HookResult]) -> None:
        """Register a hook called before deleting records.

        A decision of 'blocked' raises PermissionError.
        """
        self._pre_delete_hooks.append(hook)

    def add_pre_share_hook(self, hook: Callable[[OperationContext], HookResult]) -> None:
        """Register a hook called before sharing records."""
        self._pre_share_hooks.append(hook)

    def add_post_retrieve_hook(
        self,
        hook: Callable[[OperationContext, list[MemoryRecord]], list[MemoryRecord]],
    ) -> None:
        """Register a hook called after retrieval, before results are returned.

        The hook receives (context, records) and returns the (possibly filtered/
        redacted) list of records.
        """
        self._post_retrieve_hooks.append(hook)

    def add_post_operation_hook(self, hook: Callable[[OperationContext, HookResult], None]) -> None:
        """Register a hook called after every operation (including blocked ones).

        Use this to wire audit logging. The hook receives the context and the
        final HookResult (decision, reason).
        """
        self._post_operation_hooks.append(hook)

    # ── Internal helpers ─────────────────────────────────────────────

    def _notify_post_operation(self, ctx: OperationContext, result: HookResult) -> None:
        for hook in self._post_operation_hooks:
            hook(ctx, result)

    # ── Core operations ──────────────────────────────────────────────

    def store(
        self,
        record: MemoryRecord,
        scope: str = "private",
        access: dict[str, Any] | None = None,
    ) -> str | HookResult:
        """Store a memory record in the specified scope.

        Args:
            record: The memory record to store.
            scope: 'private' or 'shared'.
            access: Access control rules (only used for shared scope).

        Returns:
            The record_id (str) if the store was allowed, or a HookResult with
            decision='blocked' if a pre-store hook blocked the operation.

        Raises:
            ValueError: If scope is not 'private' or 'shared'.
            DuplicateRecordError: If a record with the same record_id already exists.
        """
        if scope not in ("private", "shared"):
            raise ValueError(f"Invalid scope: {scope!r}. Must be 'private' or 'shared'.")

        ctx = OperationContext(
            operation="store", agent_id=record.agent_id, scope=scope, record=record
        )

        for hook in self._pre_store_hooks:
            result = hook(ctx)
            if result.decision == "blocked":
                self._notify_post_operation(ctx, result)
                return result
            if result.decision == "redacted" and result.modified_record is not None:
                record = result.modified_record
                ctx = OperationContext(
                    operation="store", agent_id=record.agent_id, scope=scope, record=record
                )

        if scope == "private":
            record_id = self._private.store(record)
        else:
            record_id = self._shared.store(record, access_scope=access)

        self._record_user_map(record, scope)
        self._notify_post_operation(ctx, HookResult(decision="allowed"))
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
            List of matching memory records, or an empty list if none match.

        Raises:
            ValueError: If scope is not 'private' or 'shared'.
            PermissionError: If a pre-retrieve hook blocks the operation.
        """
        if scope not in ("private", "shared"):
            raise ValueError(f"Invalid scope: {scope!r}. Must be 'private' or 'shared'.")

        ctx = OperationContext(
            operation="retrieve", agent_id=query.agent_id, scope=scope, query=query
        )

        for hook in self._pre_retrieve_hooks:
            result = hook(ctx)
            if result.decision == "blocked":
                self._notify_post_operation(ctx, result)
                raise PermissionError("Retrieve blocked by compliance hook.")

        if scope == "private":
            records = self._private.retrieve(query)
        else:
            records = self._shared.retrieve(
                query, requester_role=requester_role, requester_id=requester_id
            )

        for post_hook in self._post_retrieve_hooks:
            records = post_hook(ctx, records)

        self._notify_post_operation(ctx, HookResult(decision="allowed"))
        return records

    def share(self, request: ShareRequest) -> bool:
        """Share a memory record between agents via the shared store.

        Args:
            request: Share request with source, target, and record details.

        Returns:
            True if sharing was successful.

        Raises:
            RecordNotFoundError: If the source record does not exist.
            DuplicateRecordError: If a shared copy for the target agent already exists.
            PermissionError: If blocked by compliance hook.
        """
        ctx = OperationContext(
            operation="share",
            agent_id=request.source_agent_id,
            scope="shared",
            record=MemoryRecord(
                agent_id=request.source_agent_id,
                record_id=request.record_id,
                payload={"_dummy": True},
            ),
        )

        for hook in self._pre_share_hooks:
            result = hook(ctx)
            if result.decision == "blocked":
                self._notify_post_operation(ctx, result)
                raise PermissionError("Share blocked by compliance hook.")

        success = self._shared.share(request)
        self._notify_post_operation(ctx, HookResult(decision="allowed"))
        return success

    def delete(self, request: DeleteRequest) -> bool:
        """Delete memory records from both stores.

        Args:
            request: Delete request specifying what to delete.

        Returns:
            True if any records were deleted in either store, False if no matching
            records were found (idempotent — safe to call on nonexistent records).

        Raises:
            PermissionError: If a pre-delete hook blocks the operation.
        """
        ctx = OperationContext(operation="delete", agent_id=request.agent_id, scope="private")

        for hook in self._pre_delete_hooks:
            result = hook(ctx)
            if result.decision == "blocked":
                self._notify_post_operation(ctx, result)
                raise PermissionError("Delete blocked by compliance hook.")

        private_ok = self._private.delete(request)
        shared_ok = self._shared.delete(request)
        ok = private_ok or shared_ok
        self._notify_post_operation(ctx, HookResult(decision="allowed" if ok else "blocked"))
        return ok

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
            return self._shared.search(
                agent_id, query, requester_role=requester_role, requester_id=requester_id
            )

    def forget_user(self, user_id: str) -> None:
        """Delete all records associated with a user_id (GDPR right-to-be-forgotten).

        Looks up all record_id values in user_memory_map for this user_id, deletes
        those records from both private and shared stores, removes the mapping rows,
        and logs each deletion to the audit chain as action="forget".

        Args:
            user_id: The user identifier whose data should be erased.
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT record_id, scope FROM user_memory_map WHERE user_id = ?",
                (user_id,),
            ).fetchall()

        for row in rows:
            record_id: str = row["record_id"]
            scope: str = row["scope"]

            with sqlite3.connect(self.db_path) as conn:
                if scope == "private":
                    conn.execute("DELETE FROM private_memory WHERE record_id = ?", (record_id,))
                else:
                    conn.execute("DELETE FROM shared_memory WHERE record_id = ?", (record_id,))
                conn.commit()

            entry = AuditEntry(
                op_id=str(uuid.uuid4()),
                actor=user_id,
                action="forget",
                scope=scope,
                record_id=record_id,
                decision="allowed",
                reason=f"forget_user: {user_id}",
            )
            self._audit_logger.log(entry)

        # Remove all mapping rows for this user
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM user_memory_map WHERE user_id = ?", (user_id,))
            conn.commit()
