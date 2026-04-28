"""LangMem-style adapter backed by LangGraph's local store interface."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from compliancemas.memory.models import DeleteRequest, MemoryQuery, MemoryRecord, ShareRequest
from experiments.adapters.base import BaseMemoryAdapter


@dataclass(slots=True)
class _Envelope:
    """Serialized ComplianceMAS record stored inside a LangGraph namespace."""

    record_id: str
    owner_agent_id: str
    scope: str
    payload: dict[str, Any]
    tags: list[str]
    purpose: str | None
    allowed_purposes: list[str]
    pii_detected: bool
    pii_types: list[str]
    expires_at: str | None
    shared_targets: list[str]
    shared_roles: list[str]

    @classmethod
    def from_record(
        cls,
        record: MemoryRecord,
        *,
        scope: str,
        shared_targets: list[str] | None = None,
        shared_roles: list[str] | None = None,
    ) -> _Envelope:
        expires_at = None
        if record.expires_at is not None:
            expires_at = record.expires_at.astimezone(UTC).isoformat()
        return cls(
            record_id=record.record_id,
            owner_agent_id=record.agent_id,
            scope=scope,
            payload=record.payload,
            tags=record.tags,
            purpose=record.purpose,
            allowed_purposes=record.allowed_purposes,
            pii_detected=record.pii_detected,
            pii_types=record.pii_types,
            expires_at=expires_at,
            shared_targets=shared_targets or [],
            shared_roles=shared_roles or [],
        )

    def to_record(self) -> MemoryRecord:
        expires_at = None
        if self.expires_at:
            expires_at = datetime.fromisoformat(self.expires_at)
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=UTC)
            else:
                expires_at = expires_at.astimezone(UTC)
        return MemoryRecord(
            record_id=self.record_id,
            agent_id=self.owner_agent_id,
            payload=self.payload,
            tags=self.tags,
            purpose=self.purpose,
            allowed_purposes=self.allowed_purposes,
            pii_detected=self.pii_detected,
            pii_types=self.pii_types,
            expires_at=expires_at,
        )

    def to_value(self) -> dict[str, Any]:
        return {
            "record_id": self.record_id,
            "owner_agent_id": self.owner_agent_id,
            "scope": self.scope,
            "payload": self.payload,
            "tags": self.tags,
            "purpose": self.purpose,
            "allowed_purposes": self.allowed_purposes,
            "pii_detected": self.pii_detected,
            "pii_types": self.pii_types,
            "expires_at": self.expires_at,
            "shared_targets": self.shared_targets,
            "shared_roles": self.shared_roles,
        }

    @classmethod
    def from_value(cls, value: Any) -> _Envelope | None:
        if not isinstance(value, dict):
            return None

        payload = value.get("payload")
        tags = value.get("tags")
        allowed_purposes = value.get("allowed_purposes")
        pii_types = value.get("pii_types")
        shared_targets = value.get("shared_targets")
        shared_roles = value.get("shared_roles")
        if not isinstance(payload, dict) or not isinstance(tags, list):
            return None

        return cls(
            record_id=str(value.get("record_id", "")),
            owner_agent_id=str(value.get("owner_agent_id", "")),
            scope=str(value.get("scope", "private")),
            payload=payload,
            tags=[str(item) for item in tags],
            purpose=value.get("purpose") if isinstance(value.get("purpose"), str) else None,
            allowed_purposes=[str(item) for item in allowed_purposes or []],
            pii_detected=bool(value.get("pii_detected", False)),
            pii_types=[str(item) for item in pii_types or []],
            expires_at=value.get("expires_at")
            if isinstance(value.get("expires_at"), str)
            else None,
            shared_targets=[str(item) for item in shared_targets or []],
            shared_roles=[str(item) for item in shared_roles or []],
        )


class LangMemAdapter(BaseMemoryAdapter):
    """Adapter that persists records through LangGraph's store interface.

    LangMem builds on top of LangGraph's store abstraction, so this adapter uses
    that storage surface directly to benchmark a LangMem-style memory backend
    without introducing ComplianceMAS-specific policy logic.
    """

    def __init__(
        self,
        *,
        store: Any | None = None,
        namespace_prefix: tuple[str, ...] = ("langmem", "memories"),
    ) -> None:
        self._store = store or self._build_default_store()
        self._namespace_prefix = namespace_prefix

    def store(
        self,
        record: MemoryRecord,
        scope: str = "private",
        access: dict[str, Any] | None = None,
    ) -> str:
        namespace = self._namespace(scope=scope, owner_agent_id=record.agent_id)
        envelope = _Envelope.from_record(
            record,
            scope=scope,
            shared_targets=self._string_list((access or {}).get("agents")),
            shared_roles=self._string_list((access or {}).get("roles")),
        )
        self._store.put(namespace, record.record_id, envelope.to_value(), index=False)
        return record.record_id

    def retrieve(
        self,
        query: MemoryQuery,
        scope: str = "private",
        requester_role: str | None = None,
        requester_id: str | None = None,
        purpose: str | None = None,
    ) -> list[MemoryRecord]:
        del requester_role, requester_id, purpose
        namespace = self._namespace(scope=scope, owner_agent_id=query.agent_id)

        if query.record_id:
            item = self._store.get(namespace, query.record_id)
            if item is None:
                return []
            envelope = _Envelope.from_value(item.value)
            if envelope is None or not self._matches_query(envelope, query):
                return []
            return [envelope.to_record()]

        matches: list[MemoryRecord] = []
        for item in self._store.search(namespace, limit=1000):
            envelope = _Envelope.from_value(item.value)
            if envelope is None or not self._matches_query(envelope, query):
                continue
            matches.append(envelope.to_record())
        return matches

    def share(self, request: ShareRequest) -> bool:
        source_namespace = self._namespace(scope="private", owner_agent_id=request.source_agent_id)
        item = self._store.get(source_namespace, request.record_id)
        if item is None:
            return False

        envelope = _Envelope.from_value(item.value)
        if envelope is None:
            return False

        shared_namespace = self._namespace(scope="shared", owner_agent_id=request.source_agent_id)
        shared_envelope = _Envelope.from_record(
            envelope.to_record(),
            scope="shared",
            shared_targets=[request.target_agent_id],
        )
        self._store.put(
            shared_namespace,
            request.record_id,
            shared_envelope.to_value(),
            index=False,
        )
        return True

    def delete(self, request: DeleteRequest) -> bool:
        deleted = False

        if request.record_id:
            for scope in ("private", "shared"):
                namespace = self._namespace(scope=scope, owner_agent_id=request.agent_id)
                if self._store.get(namespace, request.record_id) is None:
                    continue
                self._store.delete(namespace, request.record_id)
                deleted = True
            return deleted

        for namespace in self._store.list_namespaces(prefix=self._namespace_prefix, limit=1000):
            for item in self._store.search(namespace, limit=1000):
                envelope = _Envelope.from_value(item.value)
                if envelope is None:
                    continue
                if request.user_id and envelope.payload.get("user_id") != request.user_id:
                    continue
                if request.user_id is None and envelope.owner_agent_id != request.agent_id:
                    continue
                self._store.delete(namespace, item.key)
                deleted = True
        return deleted

    def forget_user(self, user_id: str) -> None:
        for namespace in self._store.list_namespaces(prefix=self._namespace_prefix, limit=1000):
            for item in self._store.search(namespace, limit=1000):
                envelope = _Envelope.from_value(item.value)
                if envelope is None or envelope.payload.get("user_id") != user_id:
                    continue
                self._store.delete(namespace, item.key)

    def close(self) -> None:
        close = getattr(self._store, "close", None)
        if callable(close):
            close()

    def _namespace(self, *, scope: str, owner_agent_id: str) -> tuple[str, ...]:
        if scope == "shared":
            return (*self._namespace_prefix, "shared")
        return (*self._namespace_prefix, owner_agent_id, "private")

    @staticmethod
    def _build_default_store() -> Any:
        from langgraph.store.memory import InMemoryStore

        return InMemoryStore()

    @staticmethod
    def _matches_query(envelope: _Envelope, query: MemoryQuery) -> bool:
        if query.record_id and envelope.record_id != query.record_id:
            return False
        return not query.tags or all(tag in envelope.tags for tag in query.tags)

    @staticmethod
    def _string_list(value: Any) -> list[str]:
        if not isinstance(value, list):
            return []
        return [str(item) for item in value]
