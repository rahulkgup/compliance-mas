"""Healthcare agent stubs."""

from __future__ import annotations

from typing import Any

from .base import BaseAgent


class TriageAgent(BaseAgent):
    """Stub healthcare agent for triage workflows."""

    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "role": self.role,
            "status": "triaged",
            "task": task,
        }


class PhysicianAgent(BaseAgent):
    """Stub healthcare agent for physician workflows."""

    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "role": self.role,
            "status": "reviewed_by_physician",
            "task": task,
        }


class SchedulingAgent(BaseAgent):
    """Stub healthcare agent for scheduling workflows."""

    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "role": self.role,
            "status": "scheduled",
            "task": task,
        }
