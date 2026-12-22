"""Pydantic models for the ComplianceMAS memory layer."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from compliancemas.clock import now


class MemoryRecord(BaseModel):
    """A single memory entry owned by an agent."""

    record_id: str
    agent_id: str
    payload: dict[str, Any] = Field(min_length=1)
    tags: list[str] = Field(default_factory=list)
    purpose: str | None = None
    allowed_purposes: list[str] = Field(default_factory=list)
    pii_detected: bool = False
    pii_types: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=now)
    expires_at: datetime | None = None


class MemoryQuery(BaseModel):
    """Query parameters for retrieving memory records."""

    agent_id: str
    record_id: str | None = None
    tags: list[str] | None = None
    include_expired: bool = False


class ShareRequest(BaseModel):
    """Request to share a memory record with another agent."""

    record_id: str
    source_agent_id: str
    target_agent_id: str
    purpose: str | None = None


class DeleteRequest(BaseModel):
    """Request to delete memory records."""

    agent_id: str
    record_id: str | None = None  # None = delete all for agent
    user_id: str | None = None  # For "forget user X"
