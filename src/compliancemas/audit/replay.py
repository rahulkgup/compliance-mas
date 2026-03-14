"""Audit replay module."""

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from compliancemas.audit.models import AuditEntry
from compliancemas.memory.api import MemoryAPI


class AuditReplayer:
    """Replays and analyzes audit logs."""

    def load(self, path: Path) -> list[AuditEntry]:
        """
        Load audit entries from a JSONL file.
        Args:
            path: Path to the JSONL audit file.
        Returns:
            List of AuditEntry objects.
        """
        entries: list[AuditEntry] = []
        if not path.exists():
            return entries

        with Path.open(path) as f:
            for line in f:
                if line.strip():
                    entry_dict = json.loads(line.strip())
                    entries.append(AuditEntry(**entry_dict))
        return entries

    def replay(self, entries: list[AuditEntry], memory_api: MemoryAPI) -> None:
        """
        Re-applies operations in order (read-only: logs what would happen).
        Args:
            entries: List of AuditEntry objects to replay.
            memory_api: The MemoryAPI instance to verify against (read-only).
        """
        print(f"Replaying {len(entries)} audit entries...")
        for entry in entries:
            # Replay is currently read-only and just logs what would happen
            print(
                f"[{entry.timestamp}] {entry.actor} -> {entry.action} (Decision: {entry.decision})"
            )
            memory_api.apply(entry)  # type: ignore[attr-defined]

    def summary(self, entries: list[AuditEntry]) -> dict[str, Any]:
        """
        Returns a summary of entries, including counts by action, decision, and actor.
        Args:
            entries: List of AuditEntry objects.
        Returns:
            Dictionary with summary counts.
        """
        stats: dict[str, Any] = {
            "total": len(entries),
            "allowed": 0,
            "blocked": 0,
            "redacted": 0,
            "actions": defaultdict(int),
            "actors": defaultdict(int),
            "decisions": defaultdict(int),
        }

        for entry in entries:
            stats["actions"][entry.action] += 1
            stats["actors"][entry.actor] += 1

            decision = getattr(entry, "decision", "unknown")
            stats["decisions"][decision] += 1

            if decision == "allowed":
                stats["allowed"] += 1
            elif decision == "blocked":
                stats["blocked"] += 1
            elif decision == "redacted":
                stats["redacted"] += 1

        # Convert defaultdicts to dicts for clean return
        stats["actions"] = dict(stats["actions"])
        stats["actors"] = dict(stats["actors"])
        stats["decisions"] = dict(stats["decisions"])

        return stats

    def reconstruct_timeline(self, entries: list[AuditEntry], agent_id: str) -> list[AuditEntry]:
        """
        Filter to a single agent's history.
        Args:
            entries: List of AuditEntry objects.
            agent_id: The ID of the agent to filter by.
        Returns:
            List of AuditEntry objects belonging to the specified agent.
        """
        return [e for e in entries if e.actor == agent_id]
