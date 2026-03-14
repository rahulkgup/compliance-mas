"""Unit tests for the AuditReplayer class."""

import json
from pathlib import Path
from unittest.mock import MagicMock

from compliancemas.audit.models import AuditEntry
from compliancemas.audit.replay import AuditReplayer
from compliancemas.memory.api import MemoryAPI


def test_audit_replayer_load_and_summary(tmp_path: Path):
    """Test loading entries and generating summary."""
    # Create a mock jsonl file
    log_file = tmp_path / "audit.jsonl"
    entries = [
        AuditEntry(
            op_id="1",
            actor="intake_agent",
            action="store",
            scope="private",
            decision="allowed",
        ).model_dump(mode="json"),
        AuditEntry(
            op_id="2",
            actor="research_agent",
            action="retrieve",
            scope="shared",
            decision="blocked",
            reason="No access",
        ).model_dump(mode="json"),
        AuditEntry(
            op_id="3",
            actor="intake_agent",
            action="share",
            scope="shared",
            decision="redacted",
            pii_found=["EMAIL"],
        ).model_dump(mode="json"),
    ]

    with Path.open(log_file, "w") as f:
        for entry in entries:
            f.write(json.dumps(entry) + "\n")

    replayer = AuditReplayer()
    loaded_entries = replayer.load(log_file)
    assert len(loaded_entries) == 3

    # Test summary
    summary = replayer.summary(loaded_entries)
    assert summary["total"] == 3
    assert summary["allowed"] == 1
    assert summary["blocked"] == 1
    assert summary["redacted"] == 1

    # Check aggregations
    assert summary["actions"]["store"] == 1
    assert summary["actions"]["retrieve"] == 1
    assert summary["actions"]["share"] == 1
    assert summary["actors"]["intake_agent"] == 2
    assert summary["actors"]["research_agent"] == 1


def test_audit_replayer_timeline():
    """Test reconstructing a timeline for a specific agent."""
    entries = [
        AuditEntry(op_id="1", actor="agent_a", action="store", scope="private", decision="allowed"),
        AuditEntry(
            op_id="2", actor="agent_b", action="retrieve", scope="shared", decision="allowed"
        ),
        AuditEntry(
            op_id="3", actor="agent_a", action="delete", scope="private", decision="blocked"
        ),
    ]

    replayer = AuditReplayer()
    timeline = replayer.reconstruct_timeline(entries, "agent_a")

    assert len(timeline) == 2
    assert all(e.actor == "agent_a" for e in timeline)
    assert timeline[0].op_id == "1"
    assert timeline[1].op_id == "3"


def test_audit_replayer_replay():
    """Test replaying entries (currently just prints/logs)."""
    entries = [
        AuditEntry(op_id="1", actor="agent_a", action="store", scope="private", decision="allowed"),
    ]
    replayer = AuditReplayer()

    # Mock MemoryAPI and explicitly mock the 'apply' method newly added by the user
    mock_memory_api = MagicMock(spec=MemoryAPI)
    mock_memory_api.apply = MagicMock()

    # Replay shouldn't crash
    replayer.replay(entries, mock_memory_api)

    # Verify apply was called for the entry
    mock_memory_api.apply.assert_called_once_with(entries[0])
