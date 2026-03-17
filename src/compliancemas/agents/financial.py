"""Financial agent stubs."""

from __future__ import annotations

from typing import Any

from .base import BaseAgent


class FraudAgent(BaseAgent):
    """Stub financial agent for fraud workflows."""

    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "role": self.role,
            "status": "fraud_reviewed",
            "task": task,
        }


class ComplianceAgent(BaseAgent):
    """Stub financial agent for compliance workflows."""

    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "role": self.role,
            "status": "compliance_reviewed",
            "task": task,
        }
