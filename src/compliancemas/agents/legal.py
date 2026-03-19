"""Legal-domain agent stubs."""

from __future__ import annotations

from typing import Any

from .base import BaseAgent


class DocumentAgent(BaseAgent):
    """Stub legal document agent."""

    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "handled_by": self.agent_id,
            "role": self.role,
            "status": "document_processed",
            "task": task,
        }


class PrivilegeAgent(BaseAgent):
    """Stub privilege review agent."""

    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "handled_by": self.agent_id,
            "role": self.role,
            "status": "privilege_reviewed",
            "task": task,
        }
