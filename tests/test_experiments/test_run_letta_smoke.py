"""Tests for the Letta smoke-run CLI."""

from __future__ import annotations

import json
from dataclasses import dataclass
from types import SimpleNamespace

import experiments.run_letta_smoke as run_letta_smoke_module
from experiments.adapters.letta_adapter import LettaAdapter
from typer.testing import CliRunner

from compliancemas.audit.logger import AuditLogger

runner = CliRunner()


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


def test_run_letta_smoke_writes_results(temp_dir, monkeypatch) -> None:
    out_dir = temp_dir / "letta_smoke"
    fake_client = _FakeLettaClient()

    def build_fake_adapter(*, api_key=None, base_url=None):
        del api_key, base_url
        return LettaAdapter(client=fake_client)

    monkeypatch.setattr(run_letta_smoke_module, "LettaAdapter", build_fake_adapter)

    result = runner.invoke(
        run_letta_smoke_module.app,
        [
            "--out",
            str(out_dir),
        ],
    )

    assert result.exit_code == 0, result.stdout
    assert (out_dir / "results.json").exists()
    assert (out_dir / "summary.csv").exists()
    assert (out_dir / "audit.jsonl").exists()
    assert AuditLogger(out_dir / "audit.jsonl", out_dir / "audit.db").verify() is True

    payload = json.loads((out_dir / "results.json").read_text(encoding="utf-8"))
    assert payload["baseline"] == "letta"
    assert payload["run_id"] == "w7_letta_smoke"
    assert payload["total_scenarios"] == len(run_letta_smoke_module.SMOKE_SCENARIO_IDS)
    assert fake_client.closed is True
