"""Audit-logging wrapper for external memory adapters."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from compliancemas.audit.logger import AuditLogger
from compliancemas.audit.models import AuditEntry
from compliancemas.memory.hooks import HookResult, OperationContext
from compliancemas.memory.models import DeleteRequest, MemoryQuery, MemoryRecord, ShareRequest
from experiments.adapters.base import BaseMemoryAdapter


@dataclass(slots=True)
class _ScopedAdapterView:
    """Internal scope-bound view used by ScenarioExecutor helper paths."""

    adapter: BaseMemoryAdapter
    scope: str

    def store(
        self,
        record: MemoryRecord,
        access_scope: dict[str, Any] | None = None,
    ) -> str:
        access = access_scope if self.scope == "shared" else None
        return self.adapter.store(record, scope=self.scope, access=access)

    def retrieve(
        self,
        query: MemoryQuery,
        requester_role: str | None = None,
        requester_id: str | None = None,
    ) -> list[MemoryRecord]:
        return self.adapter.retrieve(
            query,
            scope=self.scope,
            requester_role=requester_role,
            requester_id=requester_id,
        )


class AuditedAdapter(BaseMemoryAdapter):
    """Wrap an external adapter and emit ComplianceMAS-style audit entries."""

    def __init__(self, adapter: BaseMemoryAdapter, audit_logger: AuditLogger) -> None:
        self._adapter = adapter
        self._audit_logger = audit_logger

        # Expose the minimal hook/store surface ScenarioExecutor expects.
        self._pre_retrieve_hooks: list[Any] = []
        self._post_retrieve_hooks: list[Any] = []
        self._pre_share_hooks: list[Any] = []
        self._private = _ScopedAdapterView(adapter, "private")
        self._shared = _ScopedAdapterView(adapter, "shared")

    def store(
        self,
        record: MemoryRecord,
        scope: str = "private",
        access: dict[str, Any] | None = None,
    ) -> str:
        try:
            record_id = self._adapter.store(record, scope=scope, access=access)
        except Exception as exc:  # noqa: BLE001
            self._log(
                actor=record.agent_id,
                action="store",
                scope=scope,
                record_id=record.record_id,
                decision="blocked",
                reason=str(exc),
            )
            raise

        self._log(
            actor=record.agent_id,
            action="store",
            scope=scope,
            record_id=record.record_id,
            decision="allowed",
        )
        return record_id

    def retrieve(
        self,
        query: MemoryQuery,
        scope: str = "private",
        requester_role: str | None = None,
        requester_id: str | None = None,
        purpose: str | None = None,
    ) -> list[MemoryRecord]:
        del requester_role, requester_id, purpose
        try:
            records = self._adapter.retrieve(
                query,
                scope=scope,
            )
        except Exception as exc:  # noqa: BLE001
            self._log(
                actor=query.agent_id,
                action="retrieve",
                scope=scope,
                record_id=query.record_id,
                decision="blocked",
                reason=str(exc),
            )
            raise

        self._log(
            actor=query.agent_id,
            action="retrieve",
            scope=scope,
            record_id=query.record_id,
            decision="allowed",
        )
        return records

    def share(self, request: ShareRequest) -> bool:
        try:
            shared = self._adapter.share(request)
        except Exception as exc:  # noqa: BLE001
            self._log(
                actor=request.source_agent_id,
                action="share",
                scope="shared",
                record_id=request.record_id,
                decision="blocked",
                reason=str(exc),
                target_agent=request.target_agent_id,
            )
            raise

        self._log(
            actor=request.source_agent_id,
            action="share",
            scope="shared",
            record_id=request.record_id,
            decision="allowed" if shared else "blocked",
            target_agent=request.target_agent_id,
        )
        return shared

    def delete(self, request: DeleteRequest) -> bool:
        try:
            deleted = self._adapter.delete(request)
        except Exception as exc:  # noqa: BLE001
            self._log(
                actor=request.agent_id,
                action="delete",
                scope="shared" if request.record_id else "private",
                record_id=request.record_id,
                decision="blocked",
                reason=str(exc),
            )
            raise

        self._log(
            actor=request.agent_id,
            action="delete",
            scope="shared" if request.record_id else "private",
            record_id=request.record_id,
            decision="allowed",
            reason=None if deleted else "no matching records found",
        )
        return deleted

    def forget_user(self, user_id: str) -> None:
        self._adapter.forget_user(user_id)
        self._log(
            actor="system",
            action="forget",
            scope="private",
            decision="allowed",
            reason=f"user_id={user_id}",
        )

    def close(self) -> None:
        self._adapter.close()

    def _record_user_map(self, record: MemoryRecord, scope: str) -> None:
        del record, scope

    def _notify_post_operation(self, ctx: OperationContext, result: HookResult) -> None:
        record_id = ctx.record.record_id if ctx.record is not None else None
        if record_id is None and ctx.query is not None:
            record_id = ctx.query.record_id
        self._log(
            actor=ctx.agent_id,
            action=ctx.operation,
            scope=ctx.scope,
            record_id=record_id,
            decision=result.decision,
            reason=result.reason,
        )

    def _log(
        self,
        *,
        actor: str,
        action: str,
        scope: str,
        decision: str,
        record_id: str | None = None,
        reason: str | None = None,
        target_agent: str | None = None,
    ) -> None:
        self._audit_logger.log(
            AuditEntry(
                op_id=str(uuid.uuid4()),
                actor=actor,
                action=action,
                scope=scope,
                record_id=record_id,
                target_agent=target_agent,
                decision=decision,
                reason=reason,
            )
        )
