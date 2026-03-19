"""Healthcare-domain agent stubs."""

from __future__ import annotations

from typing import Any

from .base import BaseAgent


class TriageAgent(BaseAgent):
    """Stub triage agent."""

    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "handled_by": self.agent_id,
            "role": self.role,
            "status": "triaged",
            "task": task,
        }


class PhysicianAgent(BaseAgent):
    """Stub physician agent."""

    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "handled_by": self.agent_id,
            "role": self.role,
            "status": "reviewed",
            "task": task,
        }


class SchedulingAgent(BaseAgent):
    """Stub scheduling agent."""

    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "handled_by": self.agent_id,
            "role": self.role,
            "status": "scheduled",
            "task": task,
        }
