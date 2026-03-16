"""Unit tests for the CLI verify tool."""

import json
from pathlib import Path
from unittest.mock import patch

from compliancemas.audit.logger import AuditLogger
from compliancemas.audit.models import AuditEntry
from compliancemas.audit.verify import main


def test_verify_cli_valid_chain(tmp_path: Path):
    """Test validating a healthy audit chain."""
    log_file = tmp_path / "valid_audit.jsonl"
    db_file = tmp_path / "valid_audit.db"

    logger = AuditLogger(log_file, db_file)
    logger.log(
        AuditEntry(op_id="1", actor="a", action="store", scope="private", decision="allowed")
    )
    logger.log(
        AuditEntry(op_id="2", actor="b", action="retrieve", scope="shared", decision="allowed")
    )

    # Mock sys.argv to simulate CLI call
    with patch("sys.argv", ["verify.py", str(log_file), "--summary"]):
        try:
            main()
        except SystemExit as e:
            assert e.code == 0


def test_verify_cli_tampered_chain(tmp_path: Path):
    """Test validating a tampered audit chain."""
    log_file = tmp_path / "tampered_audit.jsonl"
    db_file = tmp_path / "tampered_audit.db"

    logger = AuditLogger(log_file, db_file)
    logger.log(
        AuditEntry(op_id="1", actor="a", action="store", scope="private", decision="allowed")
    )

    # Intentionally corrupt the file
    with Path.open(log_file, "a") as f:
        tampered_entry = AuditEntry(
            op_id="2",
            actor="b",
            action="retrieve",
            scope="shared",
            decision="allowed",
            prev_hash="wrong_hash",
            curr_hash="fake_hash",
        )
        f.write(json.dumps(tampered_entry.model_dump(mode="json")) + "\n")

    # Mock sys.argv to simulate CLI call
    with patch("sys.argv", ["verify.py", str(log_file), "--verbose"]):
        try:
            main()
        except SystemExit as e:
            assert e.code == 1
