"""Tests for the LangMem external-evaluation adapter."""

from __future__ import annotations

from experiments.adapters.langmem_adapter import LangMemAdapter

from compliancemas.memory.models import DeleteRequest, MemoryQuery, MemoryRecord, ShareRequest


def test_langmem_adapter_private_store_and_retrieve() -> None:
    adapter = LangMemAdapter()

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


def test_langmem_adapter_share_moves_record_into_shared_space() -> None:
    adapter = LangMemAdapter()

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


def test_langmem_adapter_delete_and_forget_user() -> None:
    adapter = LangMemAdapter()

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
