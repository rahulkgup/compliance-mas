"""Base agent abstractions for ComplianceMAS workflows."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any
from uuid import uuid4

from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.hooks import HookResult
from compliancemas.memory.models import MemoryQuery, MemoryRecord


class BaseAgent(ABC):
    """Common base class for agents that interact with the ComplianceMAS memory layer."""

    def __init__(self, agent_id: str, role: str, memory_api: MemoryAPI) -> None:
        self.agent_id = agent_id
        self.role = role
        self._memory = memory_api

    @abstractmethod
    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        """Process a task payload and return an agent-specific response."""

    def store(
        self,
        payload: dict[str, Any],
        scope: str = "private",
        *,
        record_id: str | None = None,
        tags: list[str] | None = None,
        purpose: str | None = None,
        access: dict[str, Any] | None = None,
    ) -> str | HookResult:
        """Store a payload on behalf of this agent."""
        record = MemoryRecord(
            record_id=record_id or f"{self.agent_id}_{uuid4().hex}",
            agent_id=self.agent_id,
            payload=payload,
            tags=tags or [],
            purpose=purpose,
        )
        return self._memory.store(record, scope=scope, access=access)

    def retrieve(
        self,
        record_id: str,
        scope: str = "private",
        *,
        owner_id: str | None = None,
        include_expired: bool = False,
    ) -> list[MemoryRecord]:
        """Retrieve a record for this agent, optionally from another shared-memory owner."""
        query = MemoryQuery(
            agent_id=owner_id or self.agent_id,
            record_id=record_id,
            include_expired=include_expired,
        )
        return self._memory.retrieve(
            query,
            scope=scope,
            requester_role=self.role,
            requester_id=self.agent_id,
        )
