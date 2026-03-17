"""Legal agent stubs."""

from __future__ import annotations

from typing import Any

from .base import BaseAgent


class DocumentAgent(BaseAgent):
    """Stub legal agent for document workflows."""

    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "role": self.role,
            "status": "document_processed",
            "task": task,
        }


class PrivilegeAgent(BaseAgent):
    """Stub legal agent for privilege review workflows."""

    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "role": self.role,
            "status": "privilege_checked",
            "task": task,
        }
