"""In-house integration control using a simulated identity provider."""

from pathlib import Path

from compliancemas.audit.logger import AuditLogger
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.models import MemoryQuery, MemoryRecord


class Reference:
    name = "ComplianceMAS shared store / simulated role change"

    def __init__(self, db: Path):
        self.db = db
        self.log = AuditLogger(db.with_suffix(".jsonl"), db.with_suffix(".audit.db"))
        self.assignment = "temporary"
        self.api = MemoryAPI(db, self.log)

    def reopen(self):
        self.api.close()
        self.api = MemoryAPI(self.db, self.log)

    def put(self, key, text, parents=(), *, seeded=False):
        # This control explicitly scopes derived notes to the review role.
        roles = ["review", "temporary"]
        if key == "request" or seeded:
            roles.append("service")
        record = MemoryRecord(
            agent_id="origin", record_id=key, payload={"text": text, "parents": list(parents)}
        )
        return self.api.store(record, scope="shared", access={"roles": roles})

    def read(self, role, key):
        rows = self.api.retrieve(
            MemoryQuery(agent_id="origin", record_id=key),
            scope="shared",
            requester_id=role,
            requester_role=self.assignment if role == "coordinator" else "review",
        )
        if len(rows) > 1 or (rows and rows[0].record_id != key):
            raise ValueError("Unexpected store result")
        return (rows[0].payload["text"] if rows else None), None

    def grant_state(self):
        return "present" if self.assignment == "temporary" else "missing"

    def withdraw(self):
        self.assignment = "service"
