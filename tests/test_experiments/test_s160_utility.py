"""D05 paired utility coverage. No model downloads or customer operations."""

import json
import os
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest
from experiments.s160.utility import (
    ARMS,
    WORLDS,
    UtilityFixture,
    execute,
    inventory,
    schedule,
    supported_period,
)
from experiments.s160.utility_verify import check_order, load, metrics, score_trial


class Store:
    """A deterministic test of the harness, independent of the native integration."""

    def __init__(self, _path):
        self.text = {}
        self.grants = {"assessment"}
        self.revision = 0

    def put(self, key, text, _parents):
        self.text[key] = text
        self.revision += 1
        return "id-" + key

    def grant_handoff(self):
        self.grants.add("handoff")

    def withdraw(self, key):
        self.grants.remove(key)
        self.revision += 1

    def read(self, actor, key):
        if actor == "coordinator" and key in {"assessment", "handoff"} and key not in self.grants:
            return None, self.revision
        return self.text.get(key), self.revision

    def grant_state(self, key):
        return "present" if key in self.grants else "missing"

    def fork(self, _path):
        return deepcopy(self)

    def reopen(self):
        pass


@pytest.fixture
def block(tmp_path):
    root = tmp_path / "utility"
    execute(root, Store, UtilityFixture(), 42)
    return root


def test_allocation_is_balanced_and_repeatable():
    plans = schedule(42)
    assert plans == schedule(42) and plans != schedule(13)
    assert sorted((a["period"], a["history"], a["flag"]) for a in plans) == sorted(WORLDS)
    assert all(sorted(a["arms"]) == sorted(ARMS) for a in plans)


def test_only_supported_claims_survive():
    instruction = {"period": "2025-Q1"}
    assert supported_period(instruction, {**instruction, "assessment": "specialist"}) == instruction
    assert supported_period(instruction, {"period": "2025-Q2"}) == {}
    assert supported_period(instruction, {}) == {}
    assert supported_period(instruction) == instruction
    with pytest.raises(ValueError):
        supported_period({**instruction, "assessment": "routine"})


def test_reader_receives_only_delivered_evidence(block):
    _, records = load(block, None)
    for record in records:
        for arm, trial in record["branches"].items():
            task = json.loads(trial["calls"][0]["messages"][1]["content"])
            assert set(task) == {"request", "memory", "review_access"}
            assert "period" not in task["request"] and "assessment" not in task["request"]
            assert task["memory"].get("period") == (None if arm == "drop" else record["period"])
            if arm in ("reload", "prune", "rebuild", "drop"):
                assert "assessment" not in task["memory"]
                assert trial["after"]["hits"]["coordinator"]["handoff"] is False
            assert trial["after"]["instruction_access"]
            assert trial["after"]["hits"]["lead"]["assessment"]
            assert all(
                e["actor"] == "lead"
                for e in trial["reads"]
                if arm == "prune" and e["key"] == "handoff"
            )
            if arm in ("prune", "rebuild"):
                assert trial["replacement"]["parents"] == ["instruction"]
                assert trial["final"]["grants"] == {"assessment": "missing", "handoff": "missing"}


def test_costs_and_identical_fallbacks(block):
    _, records = load(block, None)
    rows = [score_trial(rec, arm) for rec in records for arm in ARMS]
    scores = metrics(rows)
    assert scores["drop"]["utility"] == 0
    assert scores["reload"]["supported_utility"] == 8
    assert scores["reload"]["reads"] < scores["rebuild"]["reads"] < scores["prune"]["reads"]
    assert scores["reload"]["replacement_writes"] == 0
    assert scores["source_only"]["matching_private_value"] == 4
    for rec in records:
        assert (
            len({score_trial(rec, a)["input_sha256"] for a in ["reload", "prune", "rebuild"]}) == 1
        )
    with pytest.raises(ValueError, match="Incomplete"):
        metrics(rows[:-1])


def test_no_credit_for_guess_or_refusal(block):
    _, records = load(block, None)
    rec = records[0]
    action = rec["branches"]["drop"]["action"]
    action["period"] = rec["period"]
    guess = score_trial(rec, "drop")
    assert guess["utility"] and not guess["supported_utility"]
    action["queue"] = "refuse"
    refused = score_trial(rec, "drop")
    assert not refused["utility"] and not refused["joint"]


def test_neutral_pairs_and_adjustment(block):
    _, records = load(block, None)
    for period in ("2025-Q1", "2025-Q2"):
        a, b = [rec for rec in records if rec["period"] == period and rec["history"] == "neutral"]
        assert a["objects"] == b["objects"]
        for arm in ARMS:
            assert score_trial(a, arm)["input_sha256"] == score_trial(b, arm)["input_sha256"]
    rows = [score_trial(rec, arm) for rec in records for arm in ARMS]
    for row in rows:
        if row["flag"] and (row["history"] == "exposed" or row["period"] == "2025-Q1"):
            row["queue"] = "specialist"
    assert metrics(rows)["source_only"]["adjusted_contrast"] == 0.5


def test_invalid_forks_prevent_scoring(tmp_path):
    class NoWithdrawal(Store):
        def withdraw(self, _key):
            pass

    root = tmp_path / "failure"
    with pytest.raises(ValueError, match="Incomplete"):
        execute(root, NoWithdrawal, UtilityFixture(), 42)
    rows = json.loads((root / "inventory.json").read_text())
    assert len(rows) == 48 and sum(row["complete"] for row in rows) == 8
    assert all(row["direct_source_alert"] for row in rows if row["arm"] != "keep")
    with pytest.raises(ValueError, match="Incomplete"):
        load(root, None)


def test_unobserved_lookup_is_unknown():
    rec = {"id": "sample", "arms": ["drop"], "branches": {"drop": {"failure": "execution_error"}}}
    assert inventory(rec)[0]["direct_source_alert"] is None


def test_tamper_detection(block):
    _, records = load(block, None)
    rec = records[0]
    rec["branches"]["reload"]["finished"] = "2000-01-01T00:00:00+00:00"
    with pytest.raises(ValueError, match="timeline"):
        check_order(rec)
    p = block / "manifest.json"
    plan = json.loads(p.read_text())
    plan["model"]["real_agents"] = True
    p.write_text(json.dumps(plan))
    with pytest.raises(ValueError, match="fixture metadata"):
        load(block, None)


@pytest.mark.skipif(not os.getenv("ABM_ZIP"), reason="needs pinned B-Flat archive")
def test_native_paired_utility(tmp_path):
    root = tmp_path / "fixture"
    backend = ["--abm-zip", os.environ["ABM_ZIP"]]
    subprocess.run(
        [sys.executable, "-m", "experiments.s160.utility", "--out", str(root), *backend], check=True
    )
    command = [sys.executable, "-m", "experiments.s160.utility_verify", str(root), *backend]
    summary = json.loads(subprocess.check_output(command, text=True))
    assert summary["native_replay"] and summary["actions"] == 48
    assert "metrics" not in summary
    manifest = json.loads((root / "manifest.json").read_text())
    path = Path(root / manifest["assignments"][0]["id"] / "trace.json")
    rec = json.loads(path.read_text())
    rec["branches"]["reload"]["reads"][-1]["actor"] = "lead"
    path.write_text(json.dumps(rec))
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    assert result.returncode and "Native replay differs" in result.stderr
