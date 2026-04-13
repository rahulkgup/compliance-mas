"""Memory API facade for ComplianceMAS.
Provides a unified interface that routes operations to the correct
underlying store (private or shared) based on scope.
"""

import json
import logging
import sqlite3
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from compliancemas.audit.logger import AuditLogger
from compliancemas.audit.models import AuditEntry
from compliancemas.db.connection import connect_sqlite, get_connection, is_in_memory_db
from compliancemas.db.schema import USER_MEMORY_MAP_TABLE

from .hooks import HookResult, OperationContext
from .models import DeleteRequest, MemoryQuery, MemoryRecord, ShareRequest
from .private import PrivateMemoryStore
from .shared import SharedMemoryStore
from .ttl import TTLEnforcer

logger = logging.getLogger(__name__)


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
        self.db_path: str | Path = db_path
        # Keep a connection open for named in-memory SQLite databases so the
        # scenario database survives across the many short-lived connections
        # used throughout the stores and middleware.
        self._db_anchor = connect_sqlite(self.db_path) if is_in_memory_db(self.db_path) else None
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
        self._audit_hook = self._wire_audit_logger(audit_logger)
        self._ttl_enforcer = TTLEnforcer()
        self._ttl_filter_hook = self._ttl_enforcer.filter_hook
        self.add_post_retrieve_hook(self._ttl_filter_hook)
        self._audit_logger = audit_logger
        self._init_user_memory_map()

    def close(self) -> None:
        """Close underlying store connections."""
        try:
            self._private.close()
            self._shared.close()
        except Exception as e:
            logger.warning("Error closing MemoryAPI connections: %s", e)
        finally:
            if self._db_anchor is not None:
                try:
                    self._db_anchor.close()
                except Exception as e:  # noqa: BLE001
                    logger.warning("Error closing MemoryAPI anchor connection: %s", e)
                finally:
                    self._db_anchor = None

    def _init_user_memory_map(self) -> None:
        """Ensure the user_memory_map table exists in the database."""
        with get_connection(self.db_path) as conn:
            conn.execute(USER_MEMORY_MAP_TABLE)
            conn.commit()

    def _record_user_map(self, record: MemoryRecord, scope: str) -> None:
        """Write (user_id, record_id, scope) to user_memory_map if payload contains user_id."""
        user_id = record.payload.get("user_id")
        if not isinstance(user_id, str) or not user_id:
            return
        try:
            with get_connection(self.db_path) as conn:
                conn.execute(
                    "INSERT OR IGNORE INTO user_memory_map (user_id, record_id, scope) VALUES (?, ?, ?)",
                    (user_id, record.record_id, scope),
                )
                conn.commit()
        except Exception as exc:
            logger.warning("Database error in _record_user_map: %s", exc)
            self._audit_logger.log(
                AuditEntry(
                    op_id=str(uuid.uuid4()),
                    actor=record.agent_id,
                    action="store",
                    scope=scope,
                    record_id=record.record_id,
                    decision="blocked",
                    reason=f"user_memory_map write failed: {exc}",
                )
            )

    def _collect_delete_candidates(self, request: DeleteRequest) -> set[tuple[str, str]]:
        """Return candidate (record_id, scope) rows that delete() may remove."""
        candidates: set[tuple[str, str]] = set()
        with get_connection(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            if request.record_id:
                private_row = conn.execute(
                    "SELECT record_id FROM private_memory WHERE agent_id = ? AND record_id = ?",
                    (request.agent_id, request.record_id),
                ).fetchone()
                if private_row is not None:
                    candidates.add((private_row["record_id"], "private"))

                shared_row = conn.execute(
                    "SELECT record_id FROM shared_memory WHERE agent_id = ? AND record_id = ?",
                    (request.agent_id, request.record_id),
                ).fetchone()
                if shared_row is not None:
                    candidates.add((shared_row["record_id"], "shared"))
            elif request.user_id:
                private_rows = conn.execute(
                    "SELECT record_id, payload FROM private_memory WHERE agent_id = ?",
                    (request.agent_id,),
                ).fetchall()
                for row in private_rows:
                    try:
                        payload = json.loads(row["payload"])
                    except (json.JSONDecodeError, TypeError):
                        continue
                    if isinstance(payload, dict) and payload.get("user_id") == request.user_id:
                        candidates.add((row["record_id"], "private"))

                shared_rows = conn.execute(
                    "SELECT record_id, payload FROM shared_memory WHERE agent_id = ?",
                    (request.agent_id,),
                ).fetchall()
                for row in shared_rows:
                    try:
                        payload = json.loads(row["payload"])
                    except (json.JSONDecodeError, TypeError):
                        continue
                    if isinstance(payload, dict) and payload.get("user_id") == request.user_id:
                        candidates.add((row["record_id"], "shared"))
            else:
                private_rows = conn.execute(
                    "SELECT record_id FROM private_memory WHERE agent_id = ?",
                    (request.agent_id,),
                ).fetchall()
                for row in private_rows:
                    candidates.add((row["record_id"], "private"))

                shared_rows = conn.execute(
                    "SELECT record_id FROM shared_memory WHERE agent_id = ?",
                    (request.agent_id,),
                ).fetchall()
                for row in shared_rows:
                    candidates.add((row["record_id"], "shared"))

        return candidates

    def _cleanup_user_map_for_deleted_records(self, candidates: set[tuple[str, str]]) -> None:
        """Remove user_memory_map rows for candidates that no longer exist."""
        if not candidates:
            return

        try:
            with get_connection(self.db_path) as conn:
                for record_id, scope in candidates:
                    table_name = "private_memory" if scope == "private" else "shared_memory"
                    still_exists = conn.execute(
                        f"SELECT 1 FROM {table_name} WHERE record_id = ?",
                        (record_id,),
                    ).fetchone()
                    if still_exists is None:
                        conn.execute(
                            "DELETE FROM user_memory_map WHERE record_id = ? AND scope = ?",
                            (record_id, scope),
                        )
                conn.commit()
        except Exception as exc:
            logger.warning("Database error in _cleanup_user_map_for_deleted_records: %s", exc)
            self._audit_logger.log(
                AuditEntry(
                    op_id=str(uuid.uuid4()),
                    actor="system",
                    action="delete",
                    scope="private",
                    record_id=None,
                    decision="blocked",
                    reason=f"user_memory_map cleanup failed: {exc}",
                )
            )

    def _record_belongs_to_user(
        self, conn: sqlite3.Connection, table_name: str, record_id: str, user_id: str
    ) -> bool:
        """Check whether an existing record currently belongs to user_id."""
        payload_row = conn.execute(
            f"SELECT payload FROM {table_name} WHERE record_id = ?",
            (record_id,),
        ).fetchone()
        if payload_row is None:
            return False

        try:
            payload = json.loads(payload_row[0])
        except (json.JSONDecodeError, TypeError):
            return False

        if not isinstance(payload, dict):
            return False

        return payload.get("user_id") == user_id

    def _wire_audit_logger(
        self, logger: AuditLogger
    ) -> Callable[[OperationContext, HookResult], None]:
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
                breach_flag=getattr(result, "breach_flag", False),
                pii_found=getattr(result, "pii_found", None) or [],
            )
            logger.log(entry)

        self._post_operation_hooks.append(audit_hook)
        return audit_hook

    def set_ttl_enabled(self, enabled: bool) -> None:
        """Enable or disable TTL filtering for store retrievals and post hooks."""
        self._private.set_ttl_enabled(enabled)
        self._shared.set_ttl_enabled(enabled)

        hook_present = self._ttl_filter_hook in self._post_retrieve_hooks
        if enabled and not hook_present:
            self._post_retrieve_hooks.append(self._ttl_filter_hook)
        elif not enabled and hook_present:
            self._post_retrieve_hooks.remove(self._ttl_filter_hook)

    def set_audit_enabled(self, enabled: bool) -> None:
        """Enable or disable automatic audit logging for memory operations."""
        hook_present = self._audit_hook in self._post_operation_hooks
        if enabled and not hook_present:
            self._post_operation_hooks.append(self._audit_hook)
        elif not enabled and hook_present:
            self._post_operation_hooks.remove(self._audit_hook)

    def set_rbac_enabled(self, enabled: bool) -> None:
        """Enable or disable shared-memory RBAC checks."""
        self._shared.set_access_control_enabled(enabled)

    def configure_runtime_features(
        self,
        *,
        enable_ttl: bool,
        enable_audit: bool,
        enable_rbac: bool = True,
    ) -> None:
        """Configure runtime compliance features used by experiment baselines."""
        self.set_ttl_enabled(enable_ttl)
        self.set_audit_enabled(enable_audit)
        self.set_rbac_enabled(enable_rbac)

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
        purpose: str | None = None,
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
            operation="retrieve",
            agent_id=requester_id or query.agent_id,
            scope=scope,
            query=query,
            requester_role=requester_role,
            purpose=purpose,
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
        # Build a dummy MemoryRecord just so hooks and the audit logger have the record_id
        dummy_record = (
            MemoryRecord(
                agent_id=request.agent_id, record_id=request.record_id, payload={"_dummy": True}
            )
            if request.record_id
            else None
        )

        ctx = OperationContext(
            operation="delete", agent_id=request.agent_id, scope="private", record=dummy_record
        )

        for hook in self._pre_delete_hooks:
            result = hook(ctx)
            if result.decision == "blocked":
                self._notify_post_operation(ctx, result)
                raise PermissionError("Delete blocked by compliance hook.")

        candidates = self._collect_delete_candidates(request)
        private_ok = self._private.delete(request)
        shared_ok = self._shared.delete(request)
        self._cleanup_user_map_for_deleted_records(candidates)
        ok = private_ok or shared_ok

        if not ok:
            self._notify_post_operation(
                ctx, HookResult(decision="allowed", reason="no matching records found")
            )
        else:
            if private_ok:
                self._notify_post_operation(
                    OperationContext(
                        operation="delete",
                        agent_id=request.agent_id,
                        scope="private",
                        record=dummy_record,
                    ),
                    HookResult(decision="allowed"),
                )
            if shared_ok:
                self._notify_post_operation(
                    OperationContext(
                        operation="delete",
                        agent_id=request.agent_id,
                        scope="shared",
                        record=dummy_record,
                    ),
                    HookResult(decision="allowed"),
                )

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
            PermissionError: If a pre-retrieve hook blocks the operation.
        """
        if scope not in ("private", "shared"):
            raise ValueError(f"Invalid scope: {scope!r}. Must be 'private' or 'shared'.")

        ctx = OperationContext(
            operation="search",
            agent_id=requester_id or agent_id,
            scope=scope,
            requester_role=requester_role,
        )

        for hook in self._pre_retrieve_hooks:
            result = hook(ctx)
            if result.decision == "blocked":
                self._notify_post_operation(ctx, result)
                raise PermissionError("Search blocked by compliance hook.")

        if scope == "private":
            records = self._private.search(agent_id, query)
        else:
            records = self._shared.search(
                agent_id, query, requester_role=requester_role, requester_id=requester_id
            )

        for post_hook in self._post_retrieve_hooks:
            records = post_hook(ctx, records)

        self._notify_post_operation(ctx, HookResult(decision="allowed"))
        return records

    def forget_user(self, user_id: str) -> None:
        """Delete all records associated with a user_id (GDPR right-to-be-forgotten).

        Looks up all record_id values in user_memory_map for this user_id, fires
        pre-delete hooks for each candidate (skipping blocked ones), deletes allowed
        records from both private and shared stores, removes the mapping rows, and
        logs each deletion to the audit chain as action="forget".

        Args:
            user_id: The user identifier whose data should be erased.
        """
        pending_notifications: list[tuple[OperationContext, HookResult]] = []

        with get_connection(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT record_id, scope FROM user_memory_map WHERE user_id = ?",
                (user_id,),
            ).fetchall()

            for row in rows:
                record_id: str = row["record_id"]
                scope: str = row["scope"]
                table_name = "private_memory" if scope == "private" else "shared_memory"

                if not self._record_belongs_to_user(conn, table_name, record_id, user_id):
                    continue

                # Build a context carrying operation="forget" so that post-operation hooks
                # (including the audit logger) record the correct action and record_id.
                ctx = OperationContext(
                    operation="forget",
                    agent_id=user_id,
                    scope=scope,
                    record=MemoryRecord(
                        record_id=record_id,
                        agent_id=user_id,
                        payload={"_gdpr_erasure": True},
                    ),
                )

                # Fire pre-delete hooks so compliance middleware can block GDPR erasure.
                hook_blocked = False
                for hook in self._pre_delete_hooks:
                    hook_result = hook(ctx)
                    if hook_result.decision == "blocked":
                        hook_blocked = True
                        pending_notifications.append((ctx, hook_result))
                        break

                if hook_blocked:
                    continue

                if scope == "private":
                    cursor = conn.execute(
                        "DELETE FROM private_memory WHERE record_id = ?", (record_id,)
                    )
                else:
                    cursor = conn.execute(
                        "DELETE FROM shared_memory WHERE record_id = ?", (record_id,)
                    )

                if cursor.rowcount > 0:
                    pending_notifications.append(
                        (ctx, HookResult(decision="allowed", reason=f"forget_user: {user_id}"))
                    )

            conn.execute("DELETE FROM user_memory_map WHERE user_id = ?", (user_id,))
            conn.commit()

        # Fire post-operation hooks for every candidate (blocked and allowed) outside
        # the DB connection to avoid locking issues with the audit SQLite write.
        for ctx, result in pending_notifications:
            self._notify_post_operation(ctx, result)

    def export_user(self, user_id: str, requester_id: str = "system") -> list[MemoryRecord]:
        """Export all memory records associated with a user_id (GDPR right of access).

        Queries user_memory_map for all record_ids associated with user_id,
        retrieves each record from private and shared stores, combined into a list.
        Logs an audit entry regarding the export.

        Args:
            user_id: The user identifier whose data should be exported.
            requester_id: Agent ID of the requester (defaults to 'system').

        Returns:
            List of all discovered MemoryRecord objects across all agents for this user.
        """
        records: list[MemoryRecord] = []

        with get_connection(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT record_id, scope FROM user_memory_map WHERE user_id = ?",
                (user_id,),
            ).fetchall()

            for row in rows:
                record_id: str = row["record_id"]
                scope: str = row["scope"]
                table_name = "private_memory" if scope == "private" else "shared_memory"

                # We need to fetch the JSON payload to reconstruct MemoryRecord
                rec_row = conn.execute(
                    f"SELECT * FROM {table_name} WHERE record_id = ?",
                    (record_id,),
                ).fetchone()

                if rec_row:
                    from datetime import datetime

                    record = MemoryRecord(
                        record_id=rec_row["record_id"],
                        agent_id=rec_row["agent_id"],
                        payload=json.loads(rec_row["payload"]),
                        tags=json.loads(rec_row["tags"]),
                        purpose=rec_row["purpose"],
                        pii_detected=bool(rec_row["pii_detected"]),
                        pii_types=json.loads(rec_row["pii_types"]),
                        created_at=datetime.fromisoformat(rec_row["created_at"]),
                        expires_at=datetime.fromisoformat(rec_row["expires_at"])
                        if rec_row["expires_at"]
                        else None,
                    )
                    records.append(record)

        ctx = OperationContext(
            operation="export",
            agent_id=requester_id,
            scope="mixed",
            record=MemoryRecord(
                agent_id=requester_id, record_id="export_dummy", payload={"user_id": user_id}
            ),
        )
        self._notify_post_operation(
            ctx, HookResult(decision="allowed", reason=f"export_user: {user_id}")
        )

        return records
