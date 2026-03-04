from datetime import UTC, datetime

from pydantic import BaseModel, Field, ValidationError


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
    prev_hash: str = ""
    curr_hash: str = ""

    def __init__(self, **data: object) -> None:
        try:
            super().__init__(**data)
        except ValidationError as e:
            raise ValueError(str(e)) from e
