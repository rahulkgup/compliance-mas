"""Financial-domain agent stubs."""

from __future__ import annotations

from typing import Any

from .base import BaseAgent


class FraudAgent(BaseAgent):
    """Stub fraud analysis agent."""

    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "handled_by": self.agent_id,
            "role": self.role,
            "status": "fraud_reviewed",
            "task": task,
        }


class ComplianceAgent(BaseAgent):
    """Stub financial compliance agent."""

    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "handled_by": self.agent_id,
            "role": self.role,
            "status": "compliance_reviewed",
            "task": task,
        }
