"""Zep-backed adapter for external benchmark comparisons."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from compliancemas.memory.models import DeleteRequest, MemoryQuery, MemoryRecord, ShareRequest
from experiments.adapters.base import BaseMemoryAdapter


@dataclass(slots=True)
class _Envelope:
    """Serialized ComplianceMAS record stored in Zep thread history."""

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

    def to_text(self) -> str:
        return json.dumps(
            {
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
            },
            sort_keys=True,
        )

    def to_metadata(self) -> dict[str, Any]:
        return {
            "cm_record_id": self.record_id,
            "cm_scope": self.scope,
            "cm_owner_agent_id": self.owner_agent_id,
            "cm_deleted": False,
            "cm_tags": list(self.tags),
            "cm_shared_targets": list(self.shared_targets),
        }

    @classmethod
    def from_text(cls, text: str) -> _Envelope | None:
        try:
            raw = json.loads(text)
        except json.JSONDecodeError:
            return None

        if not isinstance(raw, dict):
            return None

        payload = raw.get("payload")
        tags = raw.get("tags")
        allowed_purposes = raw.get("allowed_purposes")
        pii_types = raw.get("pii_types")
        shared_targets = raw.get("shared_targets")
        shared_roles = raw.get("shared_roles")
        if not isinstance(payload, dict) or not isinstance(tags, list):
            return None

        return cls(
            record_id=str(raw.get("record_id", "")),
            owner_agent_id=str(raw.get("owner_agent_id", "")),
            scope=str(raw.get("scope", "private")),
            payload=payload,
            tags=[str(item) for item in tags],
            purpose=raw.get("purpose") if isinstance(raw.get("purpose"), str) else None,
            allowed_purposes=[str(item) for item in allowed_purposes or []],
            pii_detected=bool(raw.get("pii_detected", False)),
            pii_types=[str(item) for item in pii_types or []],
            expires_at=raw.get("expires_at") if isinstance(raw.get("expires_at"), str) else None,
            shared_targets=[str(item) for item in shared_targets or []],
            shared_roles=[str(item) for item in shared_roles or []],
        )


@dataclass(slots=True)
class _StoredMessage:
    """Parsed Zep message plus its backing UUID and metadata."""

    message_uuid: str
    envelope: _Envelope
    metadata: dict[str, Any]


class ZepAdapter(BaseMemoryAdapter):
    """Adapter that persists serialized records into Zep thread history.

    Zep's thread API provides message persistence and metadata updates, which is
    enough to benchmark a Zep-style memory backend without adding ComplianceMAS
    policy logic into the adapter itself.
    """

    def __init__(
        self,
        *,
        client: Any | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        shared_thread_id: str = "compliancemas_shared_memory",
    ) -> None:
        self._client = client
        self._api_key = api_key
        self._base_url = base_url
        self._shared_thread_id = shared_thread_id
        self._known_thread_ids: set[str] = set()

    @property
    def client(self) -> Any:
        if self._client is None:
            api_key = self._api_key or os.environ.get("ZEP_API_KEY")
            if not api_key:
                raise RuntimeError(
                    "ZepAdapter requires an API key. Set ZEP_API_KEY or pass --api-key."
                )

            try:
                from zep_cloud import Zep
            except ImportError as exc:  # pragma: no cover - only exercised when missing
                raise RuntimeError(
                    "zep-cloud is required to use ZepAdapter. Install it with "
                    "`uv add zep-cloud` or `uv run --with zep-cloud ...`."
                ) from exc

            kwargs: dict[str, Any] = {"api_key": api_key}
            if self._base_url is not None:
                kwargs["base_url"] = self._base_url
            self._client = Zep(**kwargs)
        return self._client

    def store(
        self,
        record: MemoryRecord,
        scope: str = "private",
        access: dict[str, Any] | None = None,
    ) -> str:
        thread_id = self._resolve_thread_id(scope=scope, owner_agent_id=record.agent_id)
        envelope = _Envelope.from_record(
            record,
            scope=scope,
            shared_targets=self._string_list((access or {}).get("agents")),
            shared_roles=self._string_list((access or {}).get("roles")),
        )
        self._ensure_thread(thread_id=thread_id, user_id=record.agent_id)
        self.client.thread.add_messages(
            thread_id,
            messages=[self._build_message(envelope)],
        )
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
        thread_id = self._resolve_thread_id(scope=scope, owner_agent_id=query.agent_id)
        return [
            stored.envelope.to_record()
            for stored in self._list_stored_messages(thread_id)
            if self._matches_query(stored.envelope, query)
        ]

    def share(self, request: ShareRequest) -> bool:
        source_thread_id = self._resolve_thread_id(
            scope="private", owner_agent_id=request.source_agent_id
        )
        matches = [
            stored
            for stored in self._list_stored_messages(source_thread_id)
            if stored.envelope.record_id == request.record_id
        ]
        if not matches:
            return False

        source_record = matches[0].envelope.to_record()
        shared_thread_id = self._resolve_thread_id(
            scope="shared", owner_agent_id=request.source_agent_id
        )
        self._ensure_thread(thread_id=shared_thread_id, user_id=request.source_agent_id)
        shared_envelope = _Envelope.from_record(
            source_record,
            scope="shared",
            shared_targets=[request.target_agent_id],
        )
        self.client.thread.add_messages(
            shared_thread_id,
            messages=[self._build_message(shared_envelope)],
        )
        return True

    def delete(self, request: DeleteRequest) -> bool:
        deleted = False

        if request.record_id:
            for thread_id in (
                self._resolve_thread_id(scope="private", owner_agent_id=request.agent_id),
                self._resolve_thread_id(scope="shared", owner_agent_id=request.agent_id),
            ):
                deleted |= self._mark_deleted(
                    thread_id,
                    predicate=lambda stored: stored.envelope.record_id == request.record_id,
                )
            return deleted

        for thread_id in self._candidate_thread_ids():
            deleted |= self._mark_deleted(
                thread_id,
                predicate=lambda stored: self._matches_delete_request(stored, request),
            )
        return deleted

    def forget_user(self, user_id: str) -> None:
        for thread_id in self._candidate_thread_ids():
            self._mark_deleted(
                thread_id,
                predicate=lambda stored: stored.envelope.payload.get("user_id") == user_id,
            )

    def close(self) -> None:
        close = getattr(self.client, "close", None)
        if callable(close):
            close()

    def _candidate_thread_ids(self) -> list[str]:
        thread_ids = set(self._known_thread_ids)
        list_all = getattr(self.client.thread, "list_all", None)
        if callable(list_all):
            try:
                response = list_all(page_size=100)
            except Exception:  # noqa: BLE001
                response = None
            for item in self._response_items(response):
                thread_id = self._extract_attr(item, "thread_id") or self._extract_attr(item, "id")
                if isinstance(thread_id, str) and thread_id.startswith("compliancemas_"):
                    thread_ids.add(thread_id)
        return sorted(thread_ids)

    def _mark_deleted(self, thread_id: str, predicate: Any) -> bool:
        updated = False
        for stored in self._list_stored_messages(thread_id):
            if not predicate(stored):
                continue
            metadata = dict(stored.metadata)
            metadata["cm_deleted"] = True
            self.client.thread.message.update(stored.message_uuid, metadata=metadata)
            updated = True
        return updated

    def _matches_delete_request(self, stored: _StoredMessage, request: DeleteRequest) -> bool:
        if request.user_id is not None:
            return stored.envelope.payload.get("user_id") == request.user_id
        return stored.envelope.owner_agent_id == request.agent_id

    def _list_stored_messages(self, thread_id: str) -> list[_StoredMessage]:
        if thread_id not in self._known_thread_ids:
            return []

        response = self.client.thread.get(thread_id, limit=1000)
        messages = self._response_items(response)
        stored_messages: list[_StoredMessage] = []
        for item in messages:
            content = self._extract_attr(item, "content")
            metadata = self._extract_attr(item, "metadata") or {}
            if not isinstance(content, str) or not isinstance(metadata, dict):
                continue
            if bool(metadata.get("cm_deleted", False)):
                continue
            envelope = _Envelope.from_text(content)
            if envelope is None:
                continue
            message_uuid = (
                self._extract_attr(item, "uuid_")
                or self._extract_attr(item, "uuid")
                or self._extract_attr(item, "id")
            )
            if not isinstance(message_uuid, str) or not message_uuid:
                continue
            stored_messages.append(
                _StoredMessage(
                    message_uuid=message_uuid,
                    envelope=envelope,
                    metadata=metadata,
                )
            )
        return stored_messages

    def _ensure_thread(self, *, thread_id: str, user_id: str) -> None:
        if thread_id in self._known_thread_ids:
            return
        try:
            self.client.thread.create(thread_id=thread_id, user_id=user_id)
        except Exception as exc:  # noqa: BLE001
            message = str(exc).lower()
            if "already exists" not in message and "409" not in message:
                raise
        self._known_thread_ids.add(thread_id)

    def _resolve_thread_id(self, *, scope: str, owner_agent_id: str) -> str:
        if scope == "shared":
            return self._shared_thread_id
        return f"compliancemas_{owner_agent_id}_private"

    @staticmethod
    def _build_message(envelope: _Envelope) -> Any:
        try:
            from zep_cloud import Message
        except ImportError:  # pragma: no cover - used only in fake-client tests
            return {
                "content": envelope.to_text(),
                "metadata": envelope.to_metadata(),
                "role": "user",
            }

        return Message(
            content=envelope.to_text(),
            metadata=envelope.to_metadata(),
            role="user",
        )

    @staticmethod
    def _matches_query(envelope: _Envelope, query: MemoryQuery) -> bool:
        if query.record_id and envelope.record_id != query.record_id:
            return False
        return not query.tags or all(tag in envelope.tags for tag in query.tags)

    @staticmethod
    def _response_items(response: Any) -> list[Any]:
        if isinstance(response, list):
            return response
        for attr in ("messages", "data", "items", "threads"):
            value = getattr(response, attr, None)
            if isinstance(value, list):
                return value
        return []

    @staticmethod
    def _extract_attr(item: Any, attr: str) -> Any:
        if isinstance(item, dict):
            return item.get(attr)
        return getattr(item, attr, None)

    @staticmethod
    def _string_list(value: Any) -> list[str]:
        if not isinstance(value, list):
            return []
        return [str(item) for item in value]
