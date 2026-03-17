"""Base agent abstractions for ComplianceMAS."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from typing import Any

from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.hooks import HookResult
from compliancemas.memory.models import MemoryQuery, MemoryRecord


class BaseAgent(ABC):
    """Base class for agents that interact with the compliance-aware memory layer."""

    def __init__(self, agent_id: str, role: str, memory_api: MemoryAPI) -> None:
        self.agent_id = agent_id
        self.role = role
        self._memory = memory_api

    @abstractmethod
    def process(self, task: dict[str, Any]) -> dict[str, Any]:
        """Process one task and return the agent's output payload."""

    def store(self, payload: dict[str, Any], scope: str = "private") -> str | HookResult:
        """Store a payload in memory on behalf of this agent."""
        record = MemoryRecord(
            record_id=f"{self.agent_id}_{uuid.uuid4().hex}",
            agent_id=self.agent_id,
            payload=payload,
        )
        return self._memory.store(record, scope=scope)

    def retrieve(self, record_id: str, scope: str = "private") -> list[MemoryRecord]:
        """Retrieve records for this agent, optionally by record ID."""
        query = MemoryQuery(agent_id=self.agent_id, record_id=record_id)
        return self._memory.retrieve(
            query,
            scope=scope,
            requester_role=self.role,
            requester_id=self.agent_id,
        )
