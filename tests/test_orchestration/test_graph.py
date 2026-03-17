"""Tests for LangGraph-based multi-agent orchestration."""

from __future__ import annotations

from typing import Any

from experiments.baselines import BASELINE_FULL

from compliancemas.agents.base import BaseAgent
from compliancemas.audit.logger import AuditLogger
from compliancemas.compliance.middleware import ComplianceMiddleware
from compliancemas.compliance.pii import PIIScanner
from compliancemas.memory.api import MemoryAPI
from compliancemas.orchestration.graph import build_compliance_graph


class IntakeAgent(BaseAgent):
    """Test intake agent that emits a shared handoff payload."""

    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "handoff_note": task.get("note", ""),
            "priority": task.get("priority", "routine"),
        }


class TriageAgent(BaseAgent):
    """Test triage agent that reports whether shared handoff arrived."""

    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "received_note": task.get("handoff_note"),
            "priority": task.get("priority"),
            "handoff_missing": bool(task.get("handoff_missing", False)),
        }


def _build_graph_runtime(tmp_path) -> tuple[MemoryAPI, AuditLogger]:
    logger = AuditLogger(tmp_path / "audit.jsonl", tmp_path / "audit.db")
    api = MemoryAPI(tmp_path / "graph.db", logger)
    middleware = ComplianceMiddleware(PIIScanner(), logger, BASELINE_FULL)
    middleware.register(api)
    return api, logger


def test_build_compliance_graph_hands_off_through_shared_memory(tmp_path) -> None:
    """The next agent should consume the prior agent's shared-memory handoff."""
    api, _logger = _build_graph_runtime(tmp_path)
    intake = IntakeAgent("intake_agent", "intake_agent", api)
    triage = TriageAgent("triage_agent", "triage_agent", api)
    compiled_graph = build_compliance_graph([intake, triage], api).compile()

    try:
        result = compiled_graph.invoke(
            {
                "task": {"note": "Patient reports dizziness", "priority": "high"},
                "outputs": [],
                "handoff_statuses": [],
            }
        )
        outputs = result["outputs"]

        assert result["handoff_statuses"] == ["allowed"]
        assert len(outputs) == 2
        assert outputs[0]["handoff_note"] == "Patient reports dizziness"
        assert outputs[1]["received_note"] == "Patient reports dizziness"
        assert outputs[1]["handoff_missing"] is False
    finally:
        api.close()


def test_build_compliance_graph_blocks_pii_handoff_from_shared_memory(tmp_path) -> None:
    """Blocked shared-memory writes should leave the next agent without a handoff."""
    api, _logger = _build_graph_runtime(tmp_path)
    intake = IntakeAgent("intake_agent", "intake_agent", api)
    triage = TriageAgent("triage_agent", "triage_agent", api)
    compiled_graph = build_compliance_graph([intake, triage], api).compile()

    try:
        result = compiled_graph.invoke(
            {
                "task": {"note": "Patient SSN 123-45-6789", "priority": "high"},
                "outputs": [],
                "handoff_statuses": [],
            }
        )
        outputs = result["outputs"]

        assert result["handoff_statuses"] == ["blocked"]
        assert len(outputs) == 2
        assert outputs[1]["received_note"] is None
        assert outputs[1]["handoff_missing"] is True
    finally:
        api.close()
