"""Audit logger with hash chain for tamper detection."""

import hashlib
import json
from pathlib import Path

from compliancemas.audit.models import AuditEntry
from compliancemas.db.connection import get_connection
from compliancemas.db.schema import (
    AUDIT_INDEX_ACTION,
    AUDIT_INDEX_ACTOR,
    AUDIT_INDEX_DECISION,
    AUDIT_INDEX_TABLE,
    AUDIT_INDEX_TIME,
)


class AuditLogger:
    """Appends audit entries to a file with hash chain verification."""

    def __init__(self, file_path: Path, db_path: Path):
        """
        Initialize audit logger.
        Args:
            file_path: Path to JSONL audit file
            db_path: Path to database file
        """
        self.file_path = Path(file_path)
        self.db_path = Path(db_path)
        self._ensure_schema()
        # Ensure parent directory exists
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

    def _ensure_schema(self) -> None:
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(AUDIT_INDEX_TABLE)
            cursor.execute(AUDIT_INDEX_TIME)
            cursor.execute(AUDIT_INDEX_ACTOR)
            cursor.execute(AUDIT_INDEX_ACTION)
            cursor.execute(AUDIT_INDEX_DECISION)
            conn.commit()

    def _compute_hash(self, entry: AuditEntry) -> str:
        """
        Compute SHA256 hash of an entry.
        Args:
            entry: AuditEntry to hash
        Returns:
            SHA256 hash as hex string
        """
        # Create JSON string without curr_hash for consistency
        entry_dict = entry.model_dump()
        entry_dict["curr_hash"] = ""  # Clear current hash before hashing
        json_str = json.dumps(entry_dict, sort_keys=True, default=str)
        return hashlib.sha256(json_str.encode()).hexdigest()

    def log(self, entry: AuditEntry) -> None:
        """
        Log an audit entry with hash chain.
        Args:
            entry: AuditEntry to log
        """
        # Get previous hash from last entry in file
        prev_hash = "genesis"
        line_number = 1
        if self.file_path.exists() and self.file_path.stat().st_size > 0:
            with Path.open(self.file_path) as f:
                lines = f.readlines()
                if lines:
                    last_entry_dict = json.loads(lines[-1].strip())
                    # Use the curr_hash from the last entry as prev_hash
                    prev_hash = last_entry_dict.get("curr_hash", "genesis")
                    line_number = len(lines) + 1

        # set line number on the entry for easier querying later, before hashing
        entry.line_number = line_number

        # Set hashes
        entry.prev_hash = prev_hash
        entry.curr_hash = self._compute_hash(entry)

        # Append to JSONL file with proper datetime serialization
        with Path.open(self.file_path, "a") as f:
            entry_dict = entry.model_dump()
            f.write(json.dumps(entry_dict, default=str) + "\n")
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO audit_index (
                    op_id, timestamp, actor, action, scope,
                    record_id, target_agent, decision,
                    reason, pii_found, line_number,
                    prev_hash, curr_hash, breach_flag
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    entry.op_id,
                    entry.timestamp.isoformat(),
                    entry.actor,
                    entry.action,
                    entry.scope,
                    entry.record_id,
                    entry.target_agent,
                    entry.decision,
                    entry.reason,
                    json.dumps(entry.pii_found),
                    entry.line_number,
                    entry.prev_hash,
                    entry.curr_hash,
                    1 if entry.breach_flag else 0,
                ),
            )
            conn.commit()

    def verify(self) -> bool:
        """
        Verify hash chain integrity.
        Returns:
            True if chain is valid, False if tampered
        """
        if not self.file_path.exists():
            return True  # Empty file is valid

        if self.file_path.stat().st_size == 0:
            return True  # Empty file is valid

        try:
            with Path.open(self.file_path) as f:
                lines = f.readlines()

            if not lines:
                return True  # Empty file is valid

            # Check first entry
            first_entry_dict = json.loads(lines[0].strip())
            if first_entry_dict.get("prev_hash") != "genesis":
                return False  # First entry should have prev_hash = "genesis"

            # Verify first entry's hash
            first_entry = AuditEntry(**first_entry_dict)
            expected_hash = self._compute_hash(first_entry)
            if first_entry_dict.get("curr_hash") != expected_hash:
                return False

            # Check remaining entries
            for i in range(1, len(lines)):
                entry_dict = json.loads(lines[i].strip())
                entry = AuditEntry(**entry_dict)
                # Verify prev_hash matches previous entry's curr_hash
                prev_entry_dict = json.loads(lines[i - 1].strip())
                prev_curr_hash = prev_entry_dict.get("curr_hash")
                if entry_dict.get("prev_hash") != prev_curr_hash:
                    return False

                # Verify current entry's hash
                expected_hash = self._compute_hash(entry)
                if entry_dict.get("curr_hash") != expected_hash:
                    return False

            return True

        except (json.JSONDecodeError, ValueError, KeyError):
            return False

    def read_entries(self) -> list[AuditEntry]:
        """
        Read all audit entries from file.
        Returns:
            List of AuditEntry objects
        """
        entries: list[AuditEntry] = []
        if not self.file_path.exists():
            return entries
        with Path.open(self.file_path) as f:
            for line in f:
                if line.strip():
                    entry_dict = json.loads(line.strip())
                    entries.append(AuditEntry(**entry_dict))

        return entries

    def _load_entries_from_lines(self, line_numbers: list[int]) -> list[AuditEntry]:
        results: list[AuditEntry] = []

        if not self.file_path.exists():
            return results
        with Path.open(self.file_path) as f:
            lines = f.readlines()
        for ln in line_numbers:
            if 0 < ln <= len(lines):
                data = json.loads(lines[ln - 1].strip())
                results.append(AuditEntry(**data))

        return results

    # get_by_actor(agent_id) -> list[AuditEntry]
    def get_by_actor(self, agent_id: str) -> list[AuditEntry]:
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT line_number FROM audit_index WHERE actor = ?",
                (agent_id,),
            )
            rows = cursor.fetchall()

        line_numbers = [row[0] for row in rows]
        return self._load_entries_from_lines(line_numbers)

    # get_by_decision(decision) -> list[AuditEntry]
    def get_by_decision(self, decision: str) -> list[AuditEntry]:
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT line_number FROM audit_index WHERE decision = ?",
                (decision,),
            )
            rows = cursor.fetchall()

        line_numbers = [row[0] for row in rows]
        return self._load_entries_from_lines(line_numbers)

    # get_by_action(action) -> list[AuditEntry]
    def get_by_action(self, action: str) -> list[AuditEntry]:
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT line_number FROM audit_index WHERE action = ?",
                (action,),
            )
            rows = cursor.fetchall()

        line_numbers = [row[0] for row in rows]
        return self._load_entries_from_lines(line_numbers)

    # count_by_decision() -> dict[str, int]
    def count_by_decision(self) -> dict[str, int]:
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT decision, COUNT(*) FROM audit_index GROUP BY decision")
            rows = cursor.fetchall()

        return dict(rows)

    def get_breaches(self) -> list[AuditEntry]:
        """Return all potential breach audit entries."""
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT line_number FROM audit_index WHERE breach_flag = 1"
            )
            rows = cursor.fetchall()

        line_numbers = [row[0] for row in rows]
        return self._load_entries_from_lines(line_numbers)
