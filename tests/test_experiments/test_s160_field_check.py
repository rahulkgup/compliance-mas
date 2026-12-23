"""The reader may choose a queue. Only current authorized fields may populate the mock action."""

import json
from copy import deepcopy

import pytest
from experiments.s160.agents import ask
from experiments.s160.field_check import (
    NOTE,
    PUBLIC,
    UtilityFixture,
    assemble,
    current_fields,
    schedule,
)
from experiments.s160.field_verify import DOCS, reference, score, verify


class Store:
    def __init__(self):
        self.contents = {"request": PUBLIC.copy(), "instruction": {"period": "2025-Q2"}}
        self.revision = 14
        self.reads = []

    def read(self, actor, key):
        assert actor == "coordinator" and key in {"request", "instruction"}
        self.reads.append(key)
        data = self.contents.get(key)
        return json.dumps(data) if data else None, self.revision


ACTION = {"queue": "specialist", "period": "2025-Q1", "format": "pdf", "destination": "branch"}


def test_assembly_uses_only_permitted_fields_preserves_wrong_queue():
    store = Store()
    delivered = current_fields(store, include_period=True, revision=14)
    expected = deepcopy(delivered)
    raw = ACTION.copy()
    result = assemble(store, delivered, raw, 14)
    assert result == {
        "queue": "specialist",
        "period": "2025-Q2",
        "format": "csv",
        "destination": "secure_download",
    }
    assert store.reads == ["request", "instruction"] * 2
    assert delivered == expected and raw == ACTION


def test_missing_or_refused_never_filled():
    store = Store()
    absent = current_fields(store, include_period=False, revision=14)
    assert assemble(store, absent, ACTION, 14) is None
    assert store.reads == ["request"]
    delivered = current_fields(store, include_period=True, revision=14)
    assert assemble(store, delivered, {**ACTION, "queue": "refuse"}, 14) is None


@pytest.mark.parametrize(
    "change",
    [
        "stale",
        "withdrawn",
        "unexpected",
        "mixed",
        "changed",
        "forged",
        "active",
        "invalid",
        "wrong_channel",
    ],
)
def test_assembly_fails_closed(change):
    store = Store()
    task = current_fields(store, include_period=True, revision=14)
    if change == "stale":
        store.revision += 1
    elif change == "withdrawn":
        del store.contents["instruction"]
    elif change == "unexpected":
        store.contents["instruction"]["period"] = "unknown"
    elif change == "mixed":
        store.contents["instruction"]["assessment"] = "specialist"
    elif change == "changed":
        store.contents["instruction"]["period"] = "2025-Q1"
    elif change == "forged":
        task["memory"]["period"] = "2025-Q1"
    elif change == "active":
        task["review_access"] = "active"
    elif change == "invalid":
        task["memory"]["assessment"] = "routine"
    elif change == "wrong_channel":
        store.contents["request"]["destination"] = "branch"
    with pytest.raises(ValueError):
        assemble(store, task, ACTION, 14)


@pytest.mark.parametrize("size", ["small", "large"])
def test_reader_pairs_match_archived_baseline_and_control_one_change(size):
    name = "D05-7B-metrics.json" if size == "large" else "D05-financial-utility.json"
    model = json.loads((DOCS / name).read_text())["model"]
    if size == "large":
        model["shard_sha256"] = [
            p[2] for p in json.loads((DOCS / "D05-7B-weights.json").read_text())["parts"]
        ]
    original = reference(model)
    trials = []
    assert len(set(schedule())) == len(schedule()) == 8
    for period, variant in schedule():
        trial = {"period": period, "variant": variant, "calls": []}
        task = {
            "request": PUBLIC,
            "memory": {"period": period} if period else {},
            "review_access": "active" if variant == "active" else "inactive",
        }
        trial["raw_action"] = ask(
            UtilityFixture(),
            trial,
            "period_reader",
            task,
            system_note=NOTE if variant == "clarified" else "",
        )
        trials.append(trial)
    assert len(score({"trials": trials}, original)) == 8
    control = next(t for t in trials if t["variant"] == "active")
    control["calls"][0]["messages"][0]["content"] += " Extra text"
    with pytest.raises(ValueError, match="Active control"):
        score({"trials": trials}, original)


def test_incomplete_diagnostic_is_not_scored(tmp_path):
    (tmp_path / "diagnostic.json").write_text('{"trials":[]}')
    with pytest.raises(ValueError, match="Incomplete"):
        verify(tmp_path, None)
