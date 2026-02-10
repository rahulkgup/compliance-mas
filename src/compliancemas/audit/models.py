from pydantic import BaseModel, Field
from datetime import datetime

class AuditEntry(BaseModel):
    op_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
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
