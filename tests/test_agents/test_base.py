"""Tests for BaseAgent memory delegation."""

from __future__ import annotations

from typing import Any

from compliancemas.agents.base import BaseAgent
from compliancemas.audit.logger import AuditLogger
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.models import MemoryRecord


class EchoAgent(BaseAgent):
    """Simple concrete agent used for BaseAgent tests."""

    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        return {"task": task}


def _make_memory_api(tmp_path) -> MemoryAPI:
    logger = AuditLogger(tmp_path / "audit.jsonl", tmp_path / "audit.db")
    return MemoryAPI(tmp_path / "memory.db", logger)


def test_base_agent_store_delegates_to_memory_api(tmp_path) -> None:
    api = _make_memory_api(tmp_path)
    agent = EchoAgent("triage_agent", "triage_agent", api)

    record_id = agent.store(
        {"note": "follow-up needed"},
        scope="private",
        record_id="triage_note_1",
        tags=["clinical"],
        purpose="triage_review",
    )

    assert record_id == "triage_note_1"
    stored = agent.retrieve("triage_note_1")
    assert len(stored) == 1
    assert stored[0].payload == {"note": "follow-up needed"}
    api.close()


def test_base_agent_retrieve_delegates_to_memory_api(tmp_path) -> None:
    api = _make_memory_api(tmp_path)
    api.store(
        MemoryRecord(
            record_id="private_1",
            agent_id="triage_agent",
            payload={"summary": "stable vitals"},
        ),
        scope="private",
    )
    agent = EchoAgent("triage_agent", "triage_agent", api)

    results = agent.retrieve("private_1")

    assert len(results) == 1
    assert results[0].payload == {"summary": "stable vitals"}
    api.close()


def test_base_agent_retrieve_supports_shared_owner_lookup(tmp_path) -> None:
    api = _make_memory_api(tmp_path)
    api.store(
        MemoryRecord(
            record_id="shared_handoff",
            agent_id="intake_agent",
            payload={"summary": "routine intake"},
        ),
        scope="shared",
        access={"agents": ["triage_agent"], "roles": ["triage_agent"]},
    )
    agent = EchoAgent("triage_agent", "triage_agent", api)

    results = agent.retrieve("shared_handoff", scope="shared", owner_id="intake_agent")

    assert len(results) == 1
    assert results[0].payload == {"summary": "routine intake"}
    api.close()
