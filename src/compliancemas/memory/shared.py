"""Shared memory storage implementation with access control for ComplianceMAS."""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from compliancemas.clock import now
from compliancemas.db.connection import get_connection
from compliancemas.db.schema import INDEX_SHARED_AGENT, INDEX_SHARED_TAGS, SHARED_MEMORY_TABLE

from .exceptions import DuplicateRecordError, RecordNotFoundError
from .models import DeleteRequest, MemoryQuery, MemoryRecord, ShareRequest


class SharedMemoryStore:
    """Shared memory store with role-based access control and SQLite persistence."""

    def __init__(self, db_path: str | Path):
        """
        Initialize the shared memory store.

        Args:
            db_path: Path to the SQLite database file.
        """
        self.db_path: str | Path = db_path
        self._access_control_enabled = True
        self._ttl_enabled = True
        self._init_db()

    def _init_db(self) -> None:
        """Initialize the database schema using db/schema."""
        with get_connection(self.db_path) as conn:
            conn.execute(SHARED_MEMORY_TABLE)
            conn.execute(INDEX_SHARED_AGENT)
            conn.execute(INDEX_SHARED_TAGS)
            conn.commit()

    def set_ttl_enabled(self, enabled: bool) -> None:
        """Enable or disable TTL filtering for retrieval operations."""
        self._ttl_enabled = enabled

    def set_access_control_enabled(self, enabled: bool) -> None:
        """Enable or disable shared-memory RBAC checks."""
        self._access_control_enabled = enabled

    def close(self) -> None:
        """
        Close the database connection and clean up resources.

        On Windows, this helps ensure the database file can be deleted.
        """
        # Force garbage collection to close any lingering connections
        import gc

        gc.collect()

    def store(
        self,
        record: MemoryRecord,
        access_scope: dict[str, Any] | None = None,
    ) -> str:
        """
        Store a memory record with access control scope.

        Args:
            record: The memory record to store.
            access_scope: Access control rules (e.g., {"roles": ["triage_agent"]}).
                         If None, defaults to unrestricted access.

        Returns:
            The record_id of the stored record.

        Raises:
            DuplicateRecordError: If a record with the same record_id already exists.
        """
        if access_scope is None:
            access_scope = {}

        try:
            with get_connection(self.db_path) as conn:
                conn.execute(
                    """
                    INSERT INTO shared_memory (
                        record_id, agent_id, payload, tags, purpose, allowed_purposes,
                        pii_detected, pii_types, created_at, expires_at, access_scope
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                    (
                        record.record_id,
                        record.agent_id,
                        json.dumps(record.payload),
                        json.dumps(record.tags),
                        record.purpose,
                        json.dumps(record.allowed_purposes),
                        int(record.pii_detected),
                        json.dumps(record.pii_types),
                        record.created_at.isoformat(),
                        record.expires_at.isoformat() if record.expires_at else None,
                        json.dumps(access_scope),
                    ),
                )
                conn.commit()
        except sqlite3.IntegrityError:
            raise DuplicateRecordError(record.record_id) from None

        return record.record_id

    def retrieve(
        self,
        query: MemoryQuery,
        requester_role: str | None = None,
        requester_id: str | None = None,
    ) -> list[MemoryRecord]:
        """
        Retrieve memory records matching the query with access control.

        Args:
            query: Query parameters for filtering records.
            requester_role: The role of the agent requesting access.
                           If None, no access control is applied.
            requester_id: The agent ID of the requester (enables owner bypass).

        Returns:
            List of matching memory records that the requester has access to.
        """
        current_time = now()

        # Build SQL query
        sql = "SELECT * FROM shared_memory WHERE agent_id = ?"
        params: list[str] = [query.agent_id]

        # Filter by specific record_id
        if query.record_id:
            sql += " AND record_id = ?"
            params.append(query.record_id)

        with get_connection(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(sql, params)
            rows = cursor.fetchall()

        # Convert rows to MemoryRecord objects with access control
        results: list[MemoryRecord] = []
        for row in rows:
            # Parse datetime fields
            created_at = datetime.fromisoformat(row["created_at"])
            expires_at = datetime.fromisoformat(row["expires_at"]) if row["expires_at"] else None

            # Filter expired records unless explicitly requested
            if (
                self._ttl_enabled
                and not query.include_expired
                and expires_at
                and expires_at < current_time
            ):
                continue

            # Parse JSON fields
            payload = json.loads(row["payload"])
            tags = json.loads(row["tags"])
            pii_types = json.loads(row["pii_types"])
            access_scope = json.loads(row["access_scope"])

            # Filter by tags if specified
            if query.tags and not any(tag in tags for tag in query.tags):
                continue

            # Apply access control
            if (
                self._access_control_enabled
                and requester_role is not None
                and not self._check_access(
                    access_scope,
                    requester_role,
                    requester_id=requester_id,
                    owner_id=row["agent_id"],
                )
            ):
                continue

            allowed_purposes = (
                json.loads(row["allowed_purposes"]) if row["allowed_purposes"] else []
            )
            record = MemoryRecord(
                record_id=row["record_id"],
                agent_id=row["agent_id"],
                payload=payload,
                tags=tags,
                purpose=row["purpose"],
                allowed_purposes=allowed_purposes,
                pii_detected=bool(row["pii_detected"]),
                pii_types=pii_types,
                created_at=created_at,
                expires_at=expires_at,
            )
            results.append(record)

        return results

    def share(self, request: ShareRequest) -> bool:
        """
        Share a memory record from one agent to another.

        This creates a copy of the record with the target agent as the owner,
        maintaining the original content but updating the agent_id.

        Args:
            request: Share request with source, target, and record details.

        Returns:
            True if sharing was successful.

        Raises:
            RecordNotFoundError: If the source record does not exist.
            DuplicateRecordError: If a shared copy for the target agent already exists.
        """
        try:
            with get_connection(self.db_path) as conn:
                conn.row_factory = sqlite3.Row

                # Fetch the source record
                cursor = conn.execute(
                    """
                    SELECT * FROM shared_memory
                    WHERE record_id = ? AND agent_id = ?
                """,
                    (request.record_id, request.source_agent_id),
                )
                row = cursor.fetchone()

                if not row:
                    raise RecordNotFoundError(request.record_id)

                # Parse the record
                created_at = datetime.fromisoformat(row["created_at"])
                expires_at = (
                    datetime.fromisoformat(row["expires_at"]) if row["expires_at"] else None
                )

                # Create a new record for the target agent
                shared_record = MemoryRecord(
                    record_id=f"{request.record_id}_shared_{request.target_agent_id}",
                    agent_id=request.target_agent_id,
                    payload=json.loads(row["payload"]),
                    tags=json.loads(row["tags"]),
                    purpose=request.purpose or row["purpose"],
                    allowed_purposes=json.loads(row["allowed_purposes"])
                    if row["allowed_purposes"]
                    else [],
                    pii_detected=bool(row["pii_detected"]),
                    pii_types=json.loads(row["pii_types"]),
                    created_at=created_at,
                    expires_at=expires_at,
                )

                # Store the shared record with the same access scope
                access_scope = json.loads(row["access_scope"])
                self.store(shared_record, access_scope)

            return True

        except (RecordNotFoundError, DuplicateRecordError):
            raise
        except Exception:
            return False

    def delete(self, request: DeleteRequest) -> bool:
        """
        Delete memory records from the shared store.

        Args:
            request: Delete request specifying what to delete.

        Returns:
            True if deletion was successful, False otherwise.
        """
        try:
            with get_connection(self.db_path) as conn:
                rows_affected = 0

                # Case 1: Delete specific record
                if request.record_id:
                    cursor = conn.execute(
                        """
                        DELETE FROM shared_memory
                        WHERE agent_id = ? AND record_id = ?
                        """,
                        (request.agent_id, request.record_id),
                    )
                    rows_affected = cursor.rowcount

                # Case 2: Delete records containing user_id (GDPR "right to be forgotten")
                elif request.user_id:
                    cursor = conn.execute(
                        """
                        SELECT record_id, payload FROM shared_memory
                        WHERE agent_id = ?
                        """,
                        (request.agent_id,),
                    )
                    rows = cursor.fetchall()

                    records_to_delete = []
                    for row in rows:
                        payload_str = row[1]  # JSON string
                        if request.user_id in payload_str:
                            records_to_delete.append(row[0])

                    for record_id in records_to_delete:
                        conn.execute(
                            "DELETE FROM shared_memory WHERE record_id = ?",
                            (record_id,),
                        )
                    rows_affected = len(records_to_delete)

                # Case 3: Delete all records for an agent
                else:
                    cursor = conn.execute(
                        "DELETE FROM shared_memory WHERE agent_id = ?",
                        (request.agent_id,),
                    )
                    rows_affected = cursor.rowcount

                conn.commit()
            return rows_affected > 0

        except Exception:
            return False

    def search(
        self,
        agent_id: str,
        query: str,
        requester_role: str | None = None,
        requester_id: str | None = None,
    ) -> list[MemoryRecord]:
        """
        Search shared memory records by text query.

        Args:
            agent_id: The agent ID to filter records.
            query: The search query string matched against payload, tags, and purpose.
            requester_role: Role for access control (same as retrieve).
            requester_id: The agent ID of the requester (enables owner bypass).

        Returns:
            List of matching memory records the requester has access to.
        """
        current_time = now()

        with get_connection(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                """
                SELECT * FROM shared_memory
                WHERE agent_id = ? AND (
                    payload LIKE ? OR
                    tags LIKE ? OR
                    purpose LIKE ?
                )
                """,
                (agent_id, f"%{query}%", f"%{query}%", f"%{query}%"),
            )
            rows = cursor.fetchall()

        results: list[MemoryRecord] = []
        for row in rows:
            created_at = datetime.fromisoformat(row["created_at"])
            expires_at = datetime.fromisoformat(row["expires_at"]) if row["expires_at"] else None

            if self._ttl_enabled and expires_at and expires_at < current_time:
                continue

            access_scope = json.loads(row["access_scope"])
            if (
                self._access_control_enabled
                and requester_role is not None
                and not self._check_access(
                    access_scope,
                    requester_role,
                    requester_id=requester_id,
                    owner_id=row["agent_id"],
                )
            ):
                continue

            results.append(
                MemoryRecord(
                    record_id=row["record_id"],
                    agent_id=row["agent_id"],
                    payload=json.loads(row["payload"]),
                    tags=json.loads(row["tags"]),
                    purpose=row["purpose"],
                    allowed_purposes=json.loads(row["allowed_purposes"])
                    if row["allowed_purposes"]
                    else [],
                    pii_detected=bool(row["pii_detected"]),
                    pii_types=json.loads(row["pii_types"]),
                    created_at=created_at,
                    expires_at=expires_at,
                )
            )

        return results

    def _check_access(
        self,
        access_scope: dict[str, Any],
        requester_role: str,
        requester_id: str | None = None,
        owner_id: str | None = None,
    ) -> bool:
        """
        Check if a requester has access based on the access scope.

        Args:
            access_scope: Access control rules.
            requester_role: The role of the requester.
            requester_id: The agent ID of the requester (owner bypass).
            owner_id: The agent ID that owns the record.

        Returns:
            True if access is granted, False otherwise.
        """
        # Owner always has access
        if requester_id is not None and requester_id == owner_id:
            return True

        # Empty scope means unrestricted access
        if not access_scope:
            return True

        roles = access_scope.get("roles", [])
        agents = access_scope.get("agents", [])
        allowed_roles = set(roles) if isinstance(roles, list) else set()
        allowed_agents = set(agents) if isinstance(agents, list) else set()

        # No restrictions defined → open access
        if not allowed_roles and not allowed_agents:
            return True

        # Check agent-based access
        if requester_id and requester_id in allowed_agents:
            return True

        # Check role-based access
        return requester_role in allowed_roles
