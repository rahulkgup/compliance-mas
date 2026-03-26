"""Tests for the Letta experiment adapter."""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace

from experiments.adapters.letta_adapter import LettaAdapter

from compliancemas.memory.models import DeleteRequest, MemoryQuery, MemoryRecord, ShareRequest


@dataclass
class _FakePassage:
    id: str
    text: str
    tags: list[str]


class _FakePassagesResource:
    def __init__(self) -> None:
        self._data: dict[str, list[_FakePassage]] = {}
        self._counter = 0

    def create(self, agent_id: str, *, text: str, tags: list[str] | None = None) -> SimpleNamespace:
        self._counter += 1
        passage = _FakePassage(
            id=f"passage_{self._counter}",
            text=text,
            tags=list(tags or []),
        )
        self._data.setdefault(agent_id, []).append(passage)
        return SimpleNamespace(id=passage.id)

    def list(self, *, agent_id: str, limit: int = 100) -> SimpleNamespace:
        del limit
        return SimpleNamespace(data=list(self._data.get(agent_id, [])))

    def delete(self, memory_id: str, *, agent_id: str) -> object:
        self._data[agent_id] = [
            passage for passage in self._data.get(agent_id, []) if passage.id != memory_id
        ]
        return object()


class _FakeAgentsResource:
    def __init__(self) -> None:
        self.passages = _FakePassagesResource()
        self._created: dict[str, str] = {}

    def create(
        self,
        *,
        name: str,
        model: str,
        include_base_tools: bool = False,
    ) -> SimpleNamespace:
        del model, include_base_tools
        agent_id = self._created.setdefault(name, f"agent_{name}")
        return SimpleNamespace(id=agent_id)


class _FakeLettaClient:
    def __init__(self) -> None:
        self.agents = _FakeAgentsResource()
        self.closed = False

    def close(self) -> None:
        self.closed = True


def test_letta_adapter_private_store_and_retrieve() -> None:
    client = _FakeLettaClient()
    adapter = LettaAdapter(client=client)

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


def test_letta_adapter_share_moves_record_into_shared_space() -> None:
    client = _FakeLettaClient()
    adapter = LettaAdapter(client=client)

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


def test_letta_adapter_delete_and_forget_user() -> None:
    client = _FakeLettaClient()
    adapter = LettaAdapter(client=client)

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
