# cd /path/to/repo
"""Unit tests for audit logger."""

import json
import tempfile
from datetime import datetime
from pathlib import Path

import pytest

from compliancemas.audit.logger import AuditLogger
from compliancemas.audit.models import AuditEntry


class TestAuditLogger:
    """Test the AuditLogger."""

    @pytest.fixture
    def temp_audit_file(self):
        """Create a temporary audit file for testing."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", delete=False) as f:
            temp_path = Path(f.name)
        yield temp_path
        # Cleanup
        if temp_path.exists():
            temp_path.unlink()

    @pytest.fixture
    def temp_db_file(self):
        """Create a temporary db file for testing."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".db", delete=False) as f:
            temp_path = Path(f.name)
        yield temp_path
        if temp_path.exists():
            temp_path.unlink()

    def test_create_logger(self, temp_audit_file, temp_db_file):
        """Test creating an AuditLogger."""
        logger = AuditLogger(temp_audit_file, temp_db_file)
        assert logger.file_path == temp_audit_file

    def test_log_single_entry(self, temp_audit_file, temp_db_file):
        """Test logging a single entry."""
        logger = AuditLogger(temp_audit_file, temp_db_file)
        entry = AuditEntry(
            op_id="op001",
            timestamp=datetime.now(),
            actor="agent_a",
            action="store",
            scope="private",
            decision="allowed",
        )
        logger.log(entry)
        # Verify file was created
        assert temp_audit_file.exists()
        # Verify entry was written
        with Path.open(temp_audit_file) as f:
            lines = f.readlines()
            assert len(lines) == 1
            logged_entry = json.loads(lines[0].strip())
            assert logged_entry["op_id"] == "op001"
            assert logged_entry["prev_hash"] == "genesis"

    def test_log_multiple_entries(self, temp_audit_file, temp_db_file):
        """Test logging multiple entries with hash chain."""
        logger = AuditLogger(temp_audit_file, temp_db_file)
        # Log first entry
        entry1 = AuditEntry(
            op_id="op001",
            timestamp=datetime.now(),
            actor="agent_a",
            action="store",
            scope="private",
            decision="allowed",
        )
        logger.log(entry1)
        # Log second entry
        entry2 = AuditEntry(
            op_id="op002",
            timestamp=datetime.now(),
            actor="agent_b",
            action="retrieve",
            scope="shared",
            decision="blocked",
        )
        logger.log(entry2)
        # Verify file has 2 entries
        with Path.open(temp_audit_file) as f:
            lines = f.readlines()
            assert len(lines) == 2
            # First entry
            entry1_dict = json.loads(lines[0].strip())
            assert entry1_dict["prev_hash"] == "genesis"
            # Second entry should reference first entry's hash
            entry2_dict = json.loads(lines[1].strip())
            assert entry2_dict["prev_hash"] == entry1_dict["curr_hash"]

    def test_hash_chain_consistency(self, temp_audit_file, temp_db_file):
        """This test ensures that the hash computation logic is deterministic.
        We:
        1. Read a logged entry from the file.
        2. Store the original hash.
        3. Remove the curr_hash field.
        4. Recompute the hash from remaining data.
        5. Assert that the recomputed hash matches the original.
        This verifies integrity and ensures the hash function
        behaves consistently.."""
        logger = AuditLogger(temp_audit_file, temp_db_file)
        # Log entry
        entry = AuditEntry(
            op_id="op_test",
            timestamp=datetime(2026, 2, 12, 10, 30, 0),
            actor="agent_test",
            action="store",
            scope="private",
            decision="allowed",
        )
        logger.log(entry)
        # Read logged entry from file
        with Path.open(temp_audit_file) as f:
            logged_data = json.loads(f.read())
        # Save the original hash stored in file (added this line to ensure we have the original hash before zeroing it out)
        original_hash = logged_data["curr_hash"]
        # Remove curr_hash before recomputing
        # because hash should be computed only from content fields
        logged_data["curr_hash"] = ""
        # Recompute hash using same hashing logic
        recomputed_hash = logger._compute_hash(AuditEntry(**logged_data))
        # Should match original
        # with Path.open(temp_audit_file) as f:
        # json.loads(f.read())
        # Note: hashes will differ because we zeroed out curr_hash
        # Just verify logger.verify() returns True
        # Validate deterministic behavior
        assert recomputed_hash == original_hash

    def test_verify_valid_chain(self, temp_audit_file, temp_db_file):
        """Test verifying a valid hash chain."""
        logger = AuditLogger(temp_audit_file, temp_db_file)
        # Log 3 entries
        for i in range(1, 4):
            entry = AuditEntry(
                op_id=f"op{i:03d}",
                timestamp=datetime.now(),
                actor=f"agent_{i}",
                action="store",
                scope="private",
                decision="allowed",
            )
            logger.log(entry)
        # Verify chain
        assert logger.verify() is True

    def test_verify_tampered_chain(self, temp_audit_file, temp_db_file):
        """Test detecting tampered hash chain."""
        logger = AuditLogger(temp_audit_file, temp_db_file)
        # Log entry
        entry = AuditEntry(
            op_id="op001",
            timestamp=datetime.now(),
            actor="agent_a",
            action="store",
            scope="private",
            decision="allowed",
        )
        logger.log(entry)
        # Verify valid
        assert logger.verify() is True
        # Tamper with the file
        with Path.open(temp_audit_file) as f:
            data = json.loads(f.read())
        # Change the op_id (which changes the hash)
        data["op_id"] = "modified"
        with Path.open(temp_audit_file, "w") as f:
            f.write(json.dumps(data) + "\n")
        # Verify should fail
        assert logger.verify() is False

    def test_verify_tampered_prev_hash(self, temp_audit_file, temp_db_file):
        """Test detecting tampered prev_hash."""
        logger = AuditLogger(temp_audit_file, temp_db_file)
        # Log 2 entries
        for i in range(1, 3):
            entry = AuditEntry(
                op_id=f"op{i:03d}",
                timestamp=datetime.now(),
                actor=f"agent_{i}",
                action="store",
                scope="private",
                decision="allowed",
            )
            logger.log(entry)
        # Verify valid
        assert logger.verify() is True
        # Tamper with second entry's prev_hash
        with Path.open(temp_audit_file) as f:
            lines = f.readlines()
        second_entry = json.loads(lines[1].strip())
        second_entry["prev_hash"] = "wrong_hash"
        with Path.open(temp_audit_file, "w") as f:
            f.write(lines[0])
            f.write(json.dumps(second_entry) + "\n")
        # Verify should fail
        assert logger.verify() is False

    def test_verify_empty_file(self, temp_audit_file, temp_db_file):
        """Test verifying an empty file."""
        logger = AuditLogger(temp_audit_file, temp_db_file)
        assert logger.verify() is True

    def test_verify_nonexistent_file(self, temp_audit_file, temp_db_file):
        """Test verifying a file that doesn't exist yet."""
        # Remove the temp file so it doesn't exist
        if temp_audit_file.exists():
            temp_audit_file.unlink()
        logger = AuditLogger(temp_audit_file, temp_db_file)
        assert logger.verify() is True

    def test_read_entries_empty(self, temp_audit_file, temp_db_file):
        """Test reading entries from empty file."""
        logger = AuditLogger(temp_audit_file, temp_db_file)
        entries = logger.read_entries()
        assert entries == []

    def test_read_entries(self, temp_audit_file, temp_db_file):
        """Test reading multiple entries."""
        logger = AuditLogger(temp_audit_file, temp_db_file)
        # Log 3 entries
        for i in range(1, 4):
            entry = AuditEntry(
                op_id=f"op{i:03d}",
                timestamp=datetime.now(),
                actor=f"agent_{i}",
                action="store",
                scope="private",
                decision="allowed",
            )
            logger.log(entry)
        # Read entries
        entries = logger.read_entries()
        assert len(entries) == 3
        assert entries[0].op_id == "op001"
        assert entries[1].op_id == "op002"
        assert entries[2].op_id == "op003"

    def test_log_with_pii_found(self, temp_audit_file, temp_db_file):
        """Test logging entry with PII found."""
        logger = AuditLogger(temp_audit_file, temp_db_file)
        entry = AuditEntry(
            op_id="op_pii",
            timestamp=datetime.now(),
            actor="scanner",
            action="store",
            scope="private",
            decision="blocked",
            reason="PII detected",
            pii_found=["SSN", "EMAIL", "PHONE"],
        )
        logger.log(entry)
        entries = logger.read_entries()
        assert len(entries) == 1
        assert entries[0].pii_found == ["SSN", "EMAIL", "PHONE"]
        assert entries[0].decision == "blocked"

    def test_hash_chain_with_different_actions(self, temp_audit_file, temp_db_file):
        """Test hash chain works with various action types."""
        logger = AuditLogger(temp_audit_file, temp_db_file)
        actions = ["store", "retrieve", "share", "delete", "forget", "export"]
        for _i, action in enumerate(actions):
            entry = AuditEntry(
                op_id=f"op_{action}",
                timestamp=datetime.now(),
                actor="agent_test",
                action=action,
                scope="private",
                decision="allowed",
            )
            logger.log(entry)
        # Verify all entries logged correctly
        entries = logger.read_entries()
        assert len(entries) == len(actions)
        # Verify chain is valid
        assert logger.verify() is True

    def test_log_export_action(self, temp_audit_file, temp_db_file):
        """Test logging an export action."""
        logger = AuditLogger(temp_audit_file, temp_db_file)
        entry = AuditEntry(
            op_id="op_export",
            timestamp=datetime.now(),
            actor="agent_export",
            action="export",
            scope="mixed",
            decision="allowed",
        )
        logger.log(entry)
        entries = logger.read_entries()
        assert len(entries) == 1
        assert entries[0].action == "export"
        assert entries[0].scope == "mixed"
        assert entries[0].decision == "allowed"

    def test_log_breach_detection(self, temp_audit_file, temp_db_file):
        """Test logging a breach and retrieving it via get_breaches."""
        logger = AuditLogger(temp_audit_file, temp_db_file)
        normal_entry = AuditEntry(
            op_id="op_normal",
            timestamp=datetime.now(),
            actor="agent_a",
            action="store",
            scope="private",
            decision="allowed",
        )
        breach_entry = AuditEntry(
            op_id="op_breach",
            timestamp=datetime.now(),
            actor="agent_b",
            action="share",
            scope="shared",
            decision="blocked",
            reason="PII Detected",
            breach_flag=True,
            pii_found=["SSN"],
        )
        logger.log(normal_entry)
        logger.log(breach_entry)

        breaches = logger.get_breaches()
        assert len(breaches) == 1
        assert breaches[0].op_id == "op_breach"
        assert breaches[0].breach_flag is True
        assert breaches[0].pii_found == ["SSN"]

    def test_log_deletion_propagation(self, temp_audit_file, temp_db_file):
        """Test logging a deletion propagation event."""
        logger = AuditLogger(temp_audit_file, temp_db_file)
        entry = AuditEntry(
            op_id="op_propagate",
            timestamp=datetime.now(),
            actor="system_propagator",
            action="delete",
            scope="shared",
            decision="allowed",
            reason="deletion_propagated",
        )
        logger.log(entry)
        entries = logger.read_entries()
        assert len(entries) == 1
        assert entries[0].action == "delete"
        assert entries[0].actor == "system_propagator"
        assert entries[0].reason == "deletion_propagated"
