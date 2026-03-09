"""TTL enforcement for the ComplianceMAS memory layer.

Provides a TTLEnforcer that can be registered as a post_retrieve_hook
on MemoryAPI to filter out expired records before they are returned.
"""

from datetime import UTC, datetime

from .hooks import OperationContext
from .models import MemoryQuery, MemoryRecord


class TTLEnforcer:
    """Filters expired records out of retrieve results.

    Register via MemoryAPI.add_post_retrieve_hook(TTLEnforcer().filter_hook).
    """

    def check(self, record: MemoryRecord) -> bool:
        """Return True if the record is expired."""
        if record.expires_at is None:
            return False
        return record.expires_at < datetime.now(UTC)

    def filter_expired(self, records: list[MemoryRecord]) -> list[MemoryRecord]:
        """Return records with expired entries removed."""
        return [r for r in records if not self.check(r)]

    def filter_hook(self, ctx: OperationContext, records: list[MemoryRecord]) -> list[MemoryRecord]:
        """Post-retrieve hook compatible with MemoryAPI.add_post_retrieve_hook."""
        query: MemoryQuery | None = ctx.query
        if query is not None and query.include_expired:
            return records
        return self.filter_expired(records)
