import sqlite3

from compliancemas.db.connection import get_connection
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.models import DeleteRequest


class DeletionPropagator:
    """Propagates deletions across shared memory to ensure completeness (R13)."""

    def __init__(self, memory_api: MemoryAPI) -> None:
        self.memory_api = memory_api

    def propagate(self, record_id: str, _source_agent_id: str) -> list[str]:
        """Find and delete all shared copies of record_id.
        Returns list of record_ids deleted."""
        deleted_ids = []
        prefix = f"{record_id}_shared_"

        with get_connection(self.memory_api.db_path) as conn:
            conn.row_factory = sqlite3.Row
            # Find all shared copies that originated from this record
            cursor = conn.execute(
                "SELECT record_id, agent_id FROM shared_memory WHERE record_id LIKE ?",
                (f"{prefix}%",),
            )
            rows = cursor.fetchall()

            for row in rows:
                target_record_id = row["record_id"]
                target_agent_id = row["agent_id"]

                # Delete the shared copy
                request = DeleteRequest(agent_id=target_agent_id, record_id=target_record_id)
                if self.memory_api._shared.delete(request):
                    deleted_ids.append(target_record_id)

        return deleted_ids

    def verify_complete(self, record_id: str) -> bool:
        """Confirm record_id exists in no store. Returns True if fully deleted."""
        with get_connection(self.memory_api.db_path) as conn:
            private_exists = (
                conn.execute(
                    "SELECT 1 FROM private_memory WHERE record_id = ?", (record_id,)
                ).fetchone()
                is not None
            )

            shared_exists = (
                conn.execute(
                    "SELECT 1 FROM shared_memory WHERE record_id = ? OR record_id LIKE ?",
                    (record_id, f"{record_id}_shared_%"),
                ).fetchone()
                is not None
            )

        return not private_exists and not shared_exists
