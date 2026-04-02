"""Letta-backed adapter for ComplianceMAS experiment comparisons."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from compliancemas.memory.models import DeleteRequest, MemoryQuery, MemoryRecord, ShareRequest
from experiments.adapters.base import BaseMemoryAdapter


@dataclass(slots=True)
class _Envelope:
    """Serialized record stored inside Letta archival memory."""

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
class _StoredPassage:
    """Parsed passage plus the backing Letta memory identifier."""

    memory_id: str
    envelope: _Envelope


class LettaAdapter(BaseMemoryAdapter):
    """Thin Letta adapter that stores ComplianceMAS records as archival passages.

    Private records are stored in the owning agent's archival memory. Shared records are
    stored in a dedicated adapter-managed Letta agent so the benchmark can exercise a
    shared-memory surface without adding ComplianceMAS-specific compliance logic.
    """

    def __init__(
        self,
        *,
        client: Any | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str = "openai/gpt-4o-mini",
        shared_agent_name: str = "compliancemas_shared_memory",
    ) -> None:
        self._client = client
        self._api_key = api_key
        self._base_url = base_url
        self._model = model
        self._shared_agent_name = shared_agent_name
        self._agent_map: dict[str, str] = {}

    @property
    def client(self) -> Any:
        """Build the Letta client lazily so local tests can inject a fake client."""
        if self._client is None:
            try:
                from letta_client import Letta
            except ImportError as exc:  # pragma: no cover - exercised only without dependency
                raise RuntimeError(
                    "letta-client is required to use LettaAdapter. Install it with "
                    "`uv add letta-client` or `uv run --with letta-client ...`."
                ) from exc

            kwargs: dict[str, Any] = {}
            if self._api_key is not None:
                kwargs["api_key"] = self._api_key
            if self._base_url is not None:
                kwargs["base_url"] = self._base_url
            self._client = Letta(**kwargs)
        return self._client

    def store(
        self,
        record: MemoryRecord,
        scope: str = "private",
        access: dict[str, Any] | None = None,
    ) -> str:
        shared_targets = self._string_list((access or {}).get("agents"))
        shared_roles = self._string_list((access or {}).get("roles"))
        envelope = _Envelope.from_record(
            record,
            scope=scope,
            shared_targets=shared_targets,
            shared_roles=shared_roles,
        )
        letta_agent_id = self._resolve_agent(scope=scope, agent_name=record.agent_id)
        self.client.agents.passages.create(
            letta_agent_id,
            text=envelope.to_text(),
            tags=self._passage_tags(envelope),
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
        letta_agent_id = self._resolve_agent(scope=scope, agent_name=query.agent_id)
        matches = self._list_stored_passages(letta_agent_id)
        return [
            stored.envelope.to_record()
            for stored in matches
            if self._matches_query(stored.envelope, query)
        ]

    def share(self, request: ShareRequest) -> bool:
        source_agent_id = self._resolve_agent(scope="private", agent_name=request.source_agent_id)
        source_records = [
            stored
            for stored in self._list_stored_passages(source_agent_id)
            if stored.envelope.record_id == request.record_id
        ]
        if not source_records:
            return False

        source_record = source_records[0].envelope.to_record()
        envelope = _Envelope.from_record(
            source_record,
            scope="shared",
            shared_targets=[request.target_agent_id],
        )
        shared_agent_id = self._resolve_agent(scope="shared", agent_name=request.source_agent_id)
        self.client.agents.passages.create(
            shared_agent_id,
            text=envelope.to_text(),
            tags=self._passage_tags(envelope),
        )
        return True

    def delete(self, request: DeleteRequest) -> bool:
        deleted = False
        private_agent_id = self._resolve_agent(scope="private", agent_name=request.agent_id)
        deleted |= self._delete_matches(private_agent_id, request, owner_only=True)

        shared_agent_id = self._resolve_agent(scope="shared", agent_name=request.agent_id)
        deleted |= self._delete_matches(shared_agent_id, request, owner_only=False)
        return deleted

    def forget_user(self, user_id: str) -> None:
        seen_agents = set(self._agent_map.values())
        if self._shared_agent_name not in self._agent_map:
            self._resolve_agent(scope="shared", agent_name=self._shared_agent_name)
            seen_agents = set(self._agent_map.values())

        for letta_agent_id in seen_agents:
            for stored in self._list_stored_passages(letta_agent_id):
                if stored.envelope.payload.get("user_id") != user_id:
                    continue
                self.client.agents.passages.delete(
                    stored.memory_id,
                    agent_id=letta_agent_id,
                )

    def close(self) -> None:
        close = getattr(self.client, "close", None)
        if callable(close):
            close()

    def _resolve_agent(self, *, scope: str, agent_name: str) -> str:
        key = self._shared_agent_name if scope == "shared" else agent_name
        cached = self._agent_map.get(key)
        if cached is not None:
            return cached

        created = self.client.agents.create(
            name=key,
            model=self._model,
            include_base_tools=False,
        )
        agent_id = self._extract_id(created)
        self._agent_map[key] = agent_id
        return agent_id

    def _list_stored_passages(self, letta_agent_id: str) -> list[_StoredPassage]:
        response = self.client.agents.passages.list(agent_id=letta_agent_id, limit=100)
        stored: list[_StoredPassage] = []
        for item in self._response_items(response):
            text = self._extract_attr(item, "text") or self._extract_attr(item, "content")
            memory_id = self._extract_attr(item, "id") or self._extract_attr(item, "memory_id")
            if not isinstance(text, str) or not isinstance(memory_id, str):
                continue
            envelope = _Envelope.from_text(text)
            if envelope is None:
                continue
            stored.append(_StoredPassage(memory_id=memory_id, envelope=envelope))
        return stored

    def _delete_matches(
        self, letta_agent_id: str, request: DeleteRequest, *, owner_only: bool
    ) -> bool:
        deleted = False
        for stored in self._list_stored_passages(letta_agent_id):
            envelope = stored.envelope
            if owner_only and envelope.owner_agent_id != request.agent_id:
                continue
            if request.record_id and envelope.record_id != request.record_id:
                continue
            if request.user_id and envelope.payload.get("user_id") != request.user_id:
                continue
            if (
                request.record_id is None
                and request.user_id is None
                and not owner_only
                and envelope.owner_agent_id != request.agent_id
            ):
                continue

            self.client.agents.passages.delete(
                stored.memory_id,
                agent_id=letta_agent_id,
            )
            deleted = True
        return deleted

    @staticmethod
    def _passage_tags(envelope: _Envelope) -> list[str]:
        tags = [f"cm_record:{envelope.record_id}", f"cm_scope:{envelope.scope}"]
        tags.extend(envelope.tags)
        if envelope.shared_targets:
            tags.extend(f"cm_target:{agent_id}" for agent_id in envelope.shared_targets)
        return tags

    @staticmethod
    def _matches_query(envelope: _Envelope, query: MemoryQuery) -> bool:
        if query.record_id and envelope.record_id != query.record_id:
            return False
        return not query.tags or all(tag in envelope.tags for tag in query.tags)

    @staticmethod
    def _response_items(response: Any) -> list[Any]:
        if isinstance(response, list):
            return response
        for attr in ("data", "items", "records", "passages"):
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
    def _extract_id(item: Any) -> str:
        item_id = LettaAdapter._extract_attr(item, "id")
        if not isinstance(item_id, str) or not item_id:
            raise RuntimeError("Unable to determine Letta agent id from create response.")
        return item_id

    @staticmethod
    def _string_list(value: Any) -> list[str]:
        if not isinstance(value, list):
            return []
        return [str(item) for item in value]
