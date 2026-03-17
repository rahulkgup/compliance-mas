"""HR agent stubs."""

from __future__ import annotations

from typing import Any

from .base import BaseAgent


class RecruiterAgent(BaseAgent):
    """Stub HR agent for recruiting workflows."""

    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "role": self.role,
            "status": "candidate_reviewed",
            "task": task,
        }


class ScreeningAgent(BaseAgent):
    """Stub HR agent for screening workflows."""

    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "role": self.role,
            "status": "screened",
            "task": task,
        }
