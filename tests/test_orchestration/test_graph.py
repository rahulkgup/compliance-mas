"""Tests for LangGraph orchestration helpers."""

from __future__ import annotations

from typing import Any

from experiments.baselines import BASELINE_FULL

from compliancemas.agents.base import BaseAgent
from compliancemas.audit.logger import AuditLogger
from compliancemas.compliance.middleware import ComplianceMiddleware
from compliancemas.compliance.pii import PIIScanner
from compliancemas.memory.api import MemoryAPI
from compliancemas.orchestration.graph import build_compliance_graph


class IntakeHandoffAgent(BaseAgent):
    """Agent that prepares a shared-memory handoff."""

    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        payload = task.get("payload", {})
        assert isinstance(payload, dict)
        return {
            "handoff_payload": payload,
            "next_task": {"stage": "triage"},
        }


class TriageReaderAgent(BaseAgent):
    """Agent that consumes the shared-memory handoff."""

    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "received_payload": task.get("handoff_payload"),
            "stage": task.get("stage"),
        }


def _make_memory_api(tmp_path) -> MemoryAPI:
    logger = AuditLogger(tmp_path / "audit.jsonl", tmp_path / "audit.db")
    api = MemoryAPI(tmp_path / "graph.db", logger)
    middleware = ComplianceMiddleware(PIIScanner(), logger, BASELINE_FULL)
    middleware.register(api)
    return api


def test_build_compliance_graph_handoffs_through_shared_memory(tmp_path) -> None:
    api = _make_memory_api(tmp_path)
    intake = IntakeHandoffAgent("intake_agent", "intake_agent", api)
    triage = TriageReaderAgent("triage_agent", "triage_agent", api)

    graph = build_compliance_graph([intake, triage], api).compile()
    result = graph.invoke({"task": {"payload": {"symptoms": "cough"}}})

    assert result["blocked"] is False
    assert result["outputs"]["triage_agent"]["received_payload"] == {"symptoms": "cough"}
    assert result["handoff_record_id"] is None
    api.close()


def test_build_compliance_graph_blocks_pii_shared_handoff(tmp_path) -> None:
    api = _make_memory_api(tmp_path)
    intake = IntakeHandoffAgent("intake_agent", "intake_agent", api)
    triage = TriageReaderAgent("triage_agent", "triage_agent", api)

    graph = build_compliance_graph([intake, triage], api).compile()
    result = graph.invoke({"task": {"payload": {"ssn": "123-45-6789"}}})

    assert result["blocked"] is True
    assert "PII detected" in result["error"]
    assert "triage_agent" not in result["outputs"]
    api.close()
