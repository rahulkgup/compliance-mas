"""Private memory storage implementation for ComplianceMAS."""

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from compliancemas.clock import now
from compliancemas.db.connection import get_connection
from compliancemas.db.schema import INDEX_PRIVATE_AGENT, INDEX_PRIVATE_TAGS, PRIVATE_MEMORY_TABLE

from .exceptions import DuplicateRecordError
from .models import DeleteRequest, MemoryQuery, MemoryRecord


class PrivateMemoryStore:
    """Private memory store with agent isolation and SQLite persistence."""

    def __init__(self, db_path: str | Path):
        """
        Initialize the private memory store.

        Args:
            db_path: Path to the SQLite database file.
        """
        self.db_path: str | Path = db_path
        self._ttl_enabled = True
        self._init_db()

    def close(self) -> None:
        """
        Close the database connection and clean up resources.

        On Windows, this helps ensure the database file can be deleted.
        """
        # Force garbage collection to close any lingering connections
        import gc

        gc.collect()

    def _init_db(self) -> None:
        """Initialize the database schema using the canonical statements from db.schema."""
        with get_connection(self.db_path) as conn:
            conn.execute(PRIVATE_MEMORY_TABLE)
            conn.execute(INDEX_PRIVATE_AGENT)
            conn.execute(INDEX_PRIVATE_TAGS)
            conn.commit()

    def set_ttl_enabled(self, enabled: bool) -> None:
        """Enable or disable TTL filtering for retrieval operations."""
        self._ttl_enabled = enabled

    def store(self, record: MemoryRecord) -> str:
        """
        Store a memory record.

        Args:
            record: The memory record to store.

        Returns:
            The record_id of the stored record.

        Raises:
            DuplicateRecordError: If a record with the same record_id already exists.
        """
        try:
            with get_connection(self.db_path) as conn:
                conn.execute(
                    """
                    INSERT INTO private_memory (
                        record_id, agent_id, payload, tags, purpose, allowed_purposes,
                        pii_detected, pii_types, created_at, expires_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                    ),
                )
                conn.commit()
        except sqlite3.IntegrityError:
            raise DuplicateRecordError(record.record_id) from None

        return record.record_id

    def retrieve(self, query: MemoryQuery) -> list[MemoryRecord]:
        """
        Retrieve memory records matching the query.

        Args:
            query: Query parameters for filtering records.

        Returns:
            List of matching memory records.
        """
        current_time = now()

        # Build SQL query
        sql = "SELECT * FROM private_memory WHERE agent_id = ?"
        params: list[str] = [query.agent_id]

        # Filter by specific record_id
        if query.record_id:
            sql += " AND record_id = ?"
            params.append(query.record_id)

        with get_connection(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(sql, params)
            rows = cursor.fetchall()

        # Convert rows to MemoryRecord objects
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

            # Filter by tags if specified
            if query.tags and not any(tag in tags for tag in query.tags):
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

    def delete(self, request: DeleteRequest) -> bool:
        """
        Delete memory records based on the delete request.

        Args:
            request: Delete request specifying what to delete.

        Returns:
            True if any records were deleted, False if no matching records were found.
        """
        try:
            with get_connection(self.db_path) as conn:
                rows_affected = 0

                # Case 1: Delete specific record
                if request.record_id:
                    cursor = conn.execute(
                        """
                        DELETE FROM private_memory
                        WHERE agent_id = ? AND record_id = ?
                    """,
                        (request.agent_id, request.record_id),
                    )
                    rows_affected = cursor.rowcount

                # Case 2: Delete records containing user_id (GDPR "right to be forgotten")
                elif request.user_id:
                    # Fetch all records for the agent
                    cursor = conn.execute(
                        """
                        SELECT record_id, payload FROM private_memory
                        WHERE agent_id = ?
                    """,
                        (request.agent_id,),
                    )
                    rows = cursor.fetchall()

                    # Find records containing the user_id
                    records_to_delete = []
                    for row in rows:
                        payload_str = row[1]  # JSON string
                        if request.user_id in payload_str:
                            records_to_delete.append(row[0])

                    # Delete matching records
                    for record_id in records_to_delete:
                        conn.execute(
                            """
                            DELETE FROM private_memory
                            WHERE record_id = ?
                        """,
                            (record_id,),
                        )
                    rows_affected = len(records_to_delete)

                # Case 3: Delete all records for an agent
                else:
                    cursor = conn.execute(
                        """
                        DELETE FROM private_memory
                        WHERE agent_id = ?
                    """,
                        (request.agent_id,),
                    )
                    rows_affected = cursor.rowcount

                conn.commit()
            return rows_affected > 0

        except Exception:
            return False

    def search(self, agent_id: str, query: str) -> list[MemoryRecord]:
        """
        Search memory records for a specific agent.

        This performs a simple text search on the payload.
        For more advanced semantic search, integrate with a vector database.

        Args:
            agent_id: The agent ID to filter records.
            query: The search query string.

        Returns:
            List of matching memory records.
        """
        current_time = now()

        with get_connection(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                """
                SELECT * FROM private_memory
                WHERE agent_id = ? AND (
                    payload LIKE ? OR
                    tags LIKE ? OR
                    purpose LIKE ?
                )
            """,
                (agent_id, f"%{query}%", f"%{query}%", f"%{query}%"),
            )
            rows = cursor.fetchall()

        # Convert rows to MemoryRecord objects
        results: list[MemoryRecord] = []
        for row in rows:
            # Parse datetime fields
            created_at = datetime.fromisoformat(row["created_at"])
            expires_at = datetime.fromisoformat(row["expires_at"]) if row["expires_at"] else None

            # Skip expired records
            if self._ttl_enabled and expires_at and expires_at < current_time:
                continue

            # Parse JSON fields
            payload = json.loads(row["payload"])
            tags = json.loads(row["tags"])
            pii_types = json.loads(row["pii_types"])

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
