"""Audit logger with hash chain for tamper detection."""

import json
import hashlib
from pathlib import Path
from typing import Optional
from compliancemas.audit.models import AuditEntry


class AuditLogger:
    """Appends audit entries to a file with hash chain verification."""

    def __init__(self, file_path: Path | str):
        """
        Initialize audit logger.
        
        Args:
            file_path: Path to JSONL audit file
        """
        self.file_path = Path(file_path)
        # Ensure parent directory exists
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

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
        if self.file_path.exists() and self.file_path.stat().st_size > 0:
            with open(self.file_path, "r") as f:
                lines = f.readlines()
                if lines:
                    last_entry_dict = json.loads(lines[-1].strip())
                    # Use the curr_hash from the last entry as prev_hash
                    prev_hash = last_entry_dict.get("curr_hash", "genesis")

        # Set hashes
        entry.prev_hash = prev_hash
        entry.curr_hash = self._compute_hash(entry)

        # Append to JSONL file with proper datetime serialization
        with open(self.file_path, "a") as f:
            entry_dict = entry.model_dump()
            f.write(json.dumps(entry_dict, default=str) + "\n")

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
            with open(self.file_path, "r") as f:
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
        entries = []
        if not self.file_path.exists():
            return entries

        with open(self.file_path, "r") as f:
            for line in f:
                if line.strip():
                    entry_dict = json.loads(line.strip())
                    entries.append(AuditEntry(**entry_dict))

        return entries
