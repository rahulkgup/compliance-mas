"""Tests for the Zep experiment adapter."""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

from experiments.adapters.zep_adapter import ZepAdapter

from compliancemas.memory.models import DeleteRequest, MemoryQuery, MemoryRecord, ShareRequest


@dataclass
class _FakeMessage:
    uuid_: str
    content: str
    metadata: dict[str, Any]
    role: str


class _FakeThreadMessageResource:
    def __init__(self, data: dict[str, list[_FakeMessage]]) -> None:
        self._data = data

    def update(self, message_uuid: str, *, metadata: dict[str, Any]) -> object:
        for messages in self._data.values():
            for message in messages:
                if message.uuid_ == message_uuid:
                    message.metadata = dict(metadata)
                    return object()
        raise KeyError(message_uuid)


class _FakeThreadResource:
    def __init__(self) -> None:
        self._data: dict[str, list[_FakeMessage]] = {}
        self._users: dict[str, str] = {}
        self._counter = 0
        self.message = _FakeThreadMessageResource(self._data)

    def create(self, *, thread_id: str, user_id: str) -> SimpleNamespace:
        self._data.setdefault(thread_id, [])
        self._users.setdefault(thread_id, user_id)
        return SimpleNamespace(thread_id=thread_id, user_id=user_id)

    def add_messages(self, thread_id: str, *, messages: list[Any], **_: Any) -> SimpleNamespace:
        self._data.setdefault(thread_id, [])
        for raw in messages:
            self._counter += 1
            if isinstance(raw, dict):
                content = str(raw["content"])
                metadata = dict(raw.get("metadata", {}))
                role = str(raw.get("role", "user"))
            else:
                content = str(raw.content)
                metadata = dict(getattr(raw, "metadata", {}) or {})
                role = str(getattr(raw, "role", "user"))
            self._data[thread_id].append(
                _FakeMessage(
                    uuid_=f"msg_{self._counter}",
                    content=content,
                    metadata=metadata,
                    role=role,
                )
            )
        return SimpleNamespace()

    def get(
        self,
        thread_id: str,
        *,
        limit: int | None = None,
        cursor: int | None = None,
        lastn: int | None = None,
        request_options: Any | None = None,
    ) -> SimpleNamespace:
        del limit, cursor, lastn, request_options
        return SimpleNamespace(messages=list(self._data.get(thread_id, [])))

    def delete(self, thread_id: str, *, request_options: Any | None = None) -> object:
        del request_options
        self._data.pop(thread_id, None)
        self._users.pop(thread_id, None)
        return object()

    def list_all(self, **_: Any) -> SimpleNamespace:
        threads = [SimpleNamespace(thread_id=thread_id) for thread_id in sorted(self._data)]
        return SimpleNamespace(threads=threads)


class _FakeZepClient:
    def __init__(self) -> None:
        self.thread = _FakeThreadResource()
        self.closed = False

    def close(self) -> None:
        self.closed = True


def test_zep_adapter_private_store_and_retrieve() -> None:
    client = _FakeZepClient()
    adapter = ZepAdapter(client=client)

    record = MemoryRecord(
        record_id="r1",
        agent_id="owner",
        payload={"note": "private"},
        tags=["alpha", "beta"],
    )
    adapter.store(record, scope="private")

    results = adapter.retrieve(
        MemoryQuery(agent_id="owner", record_id="r1"),
        scope="private",
    )

    assert len(results) == 1
    assert results[0].record_id == "r1"
    assert results[0].payload == {"note": "private"}


def test_zep_adapter_share_moves_record_into_shared_space() -> None:
    client = _FakeZepClient()
    adapter = ZepAdapter(client=client)

    record = MemoryRecord(
        record_id="r2",
        agent_id="source_agent",
        payload={"note": "share me"},
        tags=["handoff"],
    )
    adapter.store(record, scope="private")

    shared = adapter.share(
        ShareRequest(
            record_id="r2",
            source_agent_id="source_agent",
            target_agent_id="review_agent",
        )
    )
    results = adapter.retrieve(
        MemoryQuery(agent_id="review_agent", record_id="r2"),
        scope="shared",
    )

    assert shared is True
    assert len(results) == 1
    assert results[0].record_id == "r2"
    assert results[0].payload == {"note": "share me"}


def test_zep_adapter_delete_and_forget_user() -> None:
    client = _FakeZepClient()
    adapter = ZepAdapter(client=client)

    adapter.store(
        MemoryRecord(
            record_id="user_private",
            agent_id="owner",
            payload={"user_id": "u1", "note": "private"},
        ),
        scope="private",
    )
    adapter.store(
        MemoryRecord(
            record_id="user_shared",
            agent_id="owner",
            payload={"user_id": "u1", "note": "shared"},
        ),
        scope="shared",
    )

    deleted = adapter.delete(DeleteRequest(agent_id="owner", record_id="user_private"))
    adapter.forget_user("u1")
    private_results = adapter.retrieve(MemoryQuery(agent_id="owner"), scope="private")
    shared_results = adapter.retrieve(MemoryQuery(agent_id="owner"), scope="shared")

    assert deleted is True
    assert private_results == []
    assert shared_results == []

    adapter.close()
    assert client.closed is True
