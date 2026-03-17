"""Tests for the BaseAgent abstraction."""

from __future__ import annotations

from typing import Any

from experiments.baselines import BASELINE_FULL

from compliancemas.agents.base import BaseAgent
from compliancemas.audit.logger import AuditLogger
from compliancemas.compliance.middleware import ComplianceMiddleware
from compliancemas.compliance.pii import PIIScanner
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.hooks import HookResult


class EchoAgent(BaseAgent):
    """Concrete test agent for BaseAgent delegation checks."""

    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        return {"echo": task}


def test_base_agent_store_and_retrieve_delegate_to_memory_api(tmp_path) -> None:
    """BaseAgent.store/retrieve should round-trip through the memory API."""
    logger = AuditLogger(tmp_path / "audit.jsonl", tmp_path / "audit.db")
    api = MemoryAPI(tmp_path / "agent.db", logger)
    agent = EchoAgent("agent_1", "triage_agent", api)

    try:
        record_id = agent.store({"message": "hello"})
        assert isinstance(record_id, str)

        records = agent.retrieve(record_id)
        assert len(records) == 1
        assert records[0].record_id == record_id
        assert records[0].payload == {"message": "hello"}
    finally:
        api.close()


def test_base_agent_store_returns_hook_result_when_shared_store_is_blocked(tmp_path) -> None:
    """BaseAgent.store should surface blocked compliance results unchanged."""
    logger = AuditLogger(tmp_path / "audit.jsonl", tmp_path / "audit.db")
    api = MemoryAPI(tmp_path / "agent_blocked.db", logger)
    middleware = ComplianceMiddleware(PIIScanner(), logger, BASELINE_FULL)
    middleware.register(api)
    agent = EchoAgent("agent_1", "triage_agent", api)

    try:
        result = agent.store({"ssn": "123-45-6789"}, scope="shared")
        assert isinstance(result, HookResult)
        assert result.decision == "blocked"
        assert "PII detected" in (result.reason or "")
    finally:
        api.close()
