"""Shared memory storage implementation with access control for ComplianceMAS."""

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .models import MemoryQuery, MemoryRecord, ShareRequest


class SharedMemoryStore:
    """Shared memory store with role-based access control and SQLite persistence."""

    def __init__(self, db_path: str | Path):
        """
        Initialize the shared memory store.

        Args:
            db_path: Path to the SQLite database file.
        """
        self.db_path = Path(db_path)
        self._init_db()

    def _init_db(self) -> None:
        """Initialize the database schema."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS shared_memory (
                    record_id TEXT PRIMARY KEY,
                    agent_id TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    tags TEXT NOT NULL,
                    purpose TEXT,
                    pii_detected INTEGER NOT NULL,
                    pii_types TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT,
                    access_scope TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_shared_agent_id
                ON shared_memory(agent_id)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_shared_tags
                ON shared_memory(tags)
            """)
            conn.commit()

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
        """
        if access_scope is None:
            access_scope = {}

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO shared_memory (
                    record_id, agent_id, payload, tags, purpose,
                    pii_detected, pii_types, created_at, expires_at, access_scope
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    record.record_id,
                    record.agent_id,
                    json.dumps(record.payload),
                    json.dumps(record.tags),
                    record.purpose,
                    int(record.pii_detected),
                    json.dumps(record.pii_types),
                    record.created_at.isoformat(),
                    record.expires_at.isoformat() if record.expires_at else None,
                    json.dumps(access_scope),
                ),
            )
            conn.commit()

        return record.record_id

    def retrieve(
        self,
        query: MemoryQuery,
        requester_role: str | None = None,
    ) -> list[MemoryRecord]:
        """
        Retrieve memory records matching the query with access control.

        Args:
            query: Query parameters for filtering records.
            requester_role: The role of the agent requesting access.
                           If None, no access control is applied.

        Returns:
            List of matching memory records that the requester has access to.
        """
        current_time = datetime.now(UTC)

        # Build SQL query
        sql = "SELECT * FROM shared_memory WHERE agent_id = ?"
        params: list[str] = [query.agent_id]

        # Filter by specific record_id
        if query.record_id:
            sql += " AND record_id = ?"
            params.append(query.record_id)

        with sqlite3.connect(self.db_path) as conn:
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
            if not query.include_expired and expires_at and expires_at < current_time:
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
            if requester_role is not None and not self._check_access(access_scope, requester_role):
                continue

            record = MemoryRecord(
                record_id=row["record_id"],
                agent_id=row["agent_id"],
                payload=payload,
                tags=tags,
                purpose=row["purpose"],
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
            True if sharing was successful, False otherwise.
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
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
                    return False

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
                    pii_detected=bool(row["pii_detected"]),
                    pii_types=json.loads(row["pii_types"]),
                    created_at=created_at,
                    expires_at=expires_at,
                )

                # Store the shared record with the same access scope
                access_scope = json.loads(row["access_scope"])
                self.store(shared_record, access_scope)

            return True

        except Exception:
            return False

    def _check_access(self, access_scope: dict[str, Any], requester_role: str) -> bool:
        """
        Check if a requester has access based on the access scope.

        Args:
            access_scope: Access control rules.
            requester_role: The role of the requester.

        Returns:
            True if access is granted, False otherwise.
        """
        # Empty scope means unrestricted access
        if not access_scope:
            return True

        # Check role-based access
        if "roles" in access_scope:
            allowed_roles = access_scope["roles"]
            if requester_role in allowed_roles:
                return True

        # Default: deny access
        return False
