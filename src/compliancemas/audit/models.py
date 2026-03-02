from datetime import datetime

from pydantic import BaseModel, Field, ValidationError


class AuditEntry(BaseModel):
    """Represents a single audit log entry with hash chain fields."""

    op_id: str
    timestamp: datetime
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

    def __init__(self, **data):
        try:
            super().__init__(**data)
        except ValidationError as e:
            # Convert Pydantic ValidationError into ValueError
            raise ValueError(str(e)) from e
