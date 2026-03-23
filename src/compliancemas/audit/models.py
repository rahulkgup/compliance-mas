from datetime import UTC, datetime

from pydantic import BaseModel, Field


class AuditEntry(BaseModel):
    """Represents a single audit log entry with hash chain fields."""

    op_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    actor: str  # Agent ID or "system"
    action: str  # store | retrieve | share | delete | forget
    scope: str  # private | shared
    record_id: str | None = None
    target_agent: str | None = None
    decision: str  # allowed | blocked | redacted
    reason: str | None = None
    pii_found: list[str] = Field(default_factory=list)
    breach_flag: bool = False
    prev_hash: str = ""
    curr_hash: str = ""
    line_number: int | None = None
