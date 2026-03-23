"""Hook interfaces for MemoryAPI compliance middleware."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from compliancemas.memory.models import MemoryQuery, MemoryRecord


@dataclass
class OperationContext:
    """Context passed to every compliance hook describing the operation in flight."""

    operation: str  # store | retrieve | share | delete | forget | export
    agent_id: str
    scope: str  # private | shared
    record: MemoryRecord | None = None
    query: MemoryQuery | None = None
    requester_role: str | None = None  # Role of the agent making the request (for RBAC checks)
    purpose: str | None = None  # Stated retrieval purpose (for R11 purpose-limitation checks)


@dataclass
class HookResult:
    """Result returned by a compliance hook."""

    decision: str  # allowed | blocked | redacted
    reason: str | None = None
    modified_record: Any | None = None
    breach_flag: bool = False
    pii_found: list[str] | None = None  # populated when decision == "redacted"
