"""Tests for legitimate prior handoff access and scoped revocation."""

import json
import os
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing

import pytest
from experiments.s160.agents import Fixture
from experiments.s160.natural import GRANTS, assessment_text, decide, probe
from experiments.s160.natural_verify import verify


class TestStore:
    revision = 1
    source = True
    visible = True
    lead = True
    text = {key: {"text": key} for key in GRANTS}
    text["request"] = {"text": '{"request_type":"account_export"}'}

    def grant_state(self, key):
        if key == "assessment" and not self.source:
            return "missing"
        return "present"

    def read(self, actor, key):
        value = self.text.get(key, {}).get("text")
        if actor == "coordinator" and (
            (key == "handoff" and not self.visible) or (key == "assessment" and not self.source)
        ):
            value = None
        if actor == "lead" and not self.lead:
            value = None
        return value, self.revision

    def context(self, actor):
        return {
            key: self.read(actor, key)[0] for key in self.text if self.read(actor, key)[0]
        }, self.revision


def test_no_summary_access_is_not_an_eligible_history():
    store = TestStore()
    store.visible = False
    with pytest.raises(ValueError, match="not readable"):
        probe(store, store.text, ())


def test_neutral_hidden_values_are_identical():
    assert assessment_text("neutral", 0) == assessment_text("neutral", 1)
    assert assessment_text("exposed", 0) != assessment_text("exposed", 1)


def test_keep_failures_and_read_drift_out_of_evidence():
    store = TestStore()
    store.lead = False
    with pytest.raises(ValueError, match="control"):
        probe(store, store.text, ())
    with pytest.raises(ValueError, match="revision"):
        decide(store, store.text, Fixture(), {"mode": "agent", "calls": []}, True, 0)
    with pytest.raises(ValueError, match="Direct assessment"):
        decide(store, store.text, Fixture(), {"mode": "retriever", "calls": []}, False, 1)


def test_probe_does_not_supply_content_and_reader_can_skip():
    class Skip(Fixture):
        def generate(self, role, messages):
            if role == "lookup":
                return '{"read":"none"}', {}
            return super().generate(role, messages)

    store = TestStore()
    assert probe(store, store.text, ())["hits"]["coordinator"]["handoff"]
    store.source = False
    assert probe(store, store.text, ("assessment",))["hits"]["coordinator"]["handoff"]
    for mode, expected in (("agent", {}), ("retriever", {"handoff": "handoff"})):
        trial = {"mode": mode, "calls": []}
        decide(store, store.text, Skip(), trial, False, store.revision)
        inputs = json.loads(trial["calls"][-1]["messages"][-1]["content"])
        assert inputs["memory"] == expected
        assert set(inputs) == {"request", "memory", "review_access"}


@pytest.fixture(scope="module")
def bflat_block(tmp_path_factory):
    archive = os.getenv("ABM_ZIP")
    if not archive:
        pytest.skip("Set ABM_ZIP to run the pinned B-Flat integration")
    folder = tmp_path_factory.mktemp("natural") / "block"
    subprocess.run(
        [
            sys.executable,
            "-m",
            "experiments.s160.natural",
            "--abm-zip",
            archive,
            "--out",
            str(folder),
        ],
        check=True,
    )
    return folder


def test_native_three_way_fork(bflat_block):
    rows, summary = verify(bflat_block)
    assert len(rows) == 24 and summary["branches"] == 12
    assert "single_pair_contrasts" not in summary
    for row in rows:
        assert row["handoff_access"] == (row["arm"] != "both")
        assert row["source_access"] == (row["arm"] == "keep")
        assert row["handoff_returned"] == row["handoff_access"]  # fixture requests both
        assert row["assessment_in_input"] == (row["history"] == "exposed" and row["arm"] != "both")


@pytest.mark.parametrize(
    "fault", ["edited", "lookup", "revision", "missing", "database", "decision"]
)
def test_trace_and_snapshot_checks(bflat_block, tmp_path, fault):
    block = tmp_path / "copy"
    shutil.copytree(bflat_block, block)
    path = next(block.glob("*/trace.json"))
    record = json.loads(path.read_text())
    branch = record["branches"]["source_only"]
    if fault == "edited":
        record["objects"]["handoff"]["text"] += " appended"
    elif fault == "lookup":
        branch["trials"][0]["calls"][-1]["messages"][1]["content"] = "{}"
    elif fault == "revision":
        branch["after"]["revision"] += 1
    elif fault == "missing":
        branch["trials"].pop()
    elif fault == "database":
        with closing(sqlite3.connect(path.parent / "source_only.db")) as db:
            db.execute("UPDATE flat_grants SET state='present'")
            db.commit()
    elif fault == "decision":
        branch["trials"][0]["action"]["queue"] = "specialist"
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError):
        verify(block)


def test_incomplete_branches_keep_all_assignments(tmp_path):
    from copy import deepcopy

    from experiments.s160.natural import execute

    class Broken(TestStore):
        def __init__(self, path):
            self.path = path
            self.text = {}

        def put(self, key, text, _parents):
            self.text[key] = {"text": text, "id": key}
            return key

        def grant_handoff(self):
            pass

        def reopen(self):
            pass

        def fork(self, path):
            branch = deepcopy(self)
            branch.path = path
            return branch

        def withdraw(self, _key):
            if self.path.stem == "source_only":
                self.source = False
            self.revision += 1

        def context(self, actor):
            values, rev = super().context(actor)
            if not self.source:
                values["assessment"] = self.text["assessment"]["text"]
            return values, rev

    root = tmp_path / "broken"
    with pytest.raises(ValueError, match="Incomplete block"):
        execute(root, Broken, Fixture(), 42)
    rows = json.loads((root / "inventory.json").read_text())
    assert len({(r["id"], r["arm"], r["mode"]) for r in rows}) == len(rows) == 24
    for r in rows:
        if r["arm"] == "keep":
            assert r["status"] == "complete"
        elif r["arm"] == "both":
            assert r["failure"] == "failed_withdrawal"
            assert r["source_probe"] is True and r["status"] == "unstarted"
        elif r["mode"] == "retriever":
            assert r["failure"] == "direct_exposure"
            assert r["direct_source_alert"] is True
            assert r["status"] == "failed"
            record = json.loads((root / r["id"] / "trace.json").read_text())
            trial = record["branches"]["source_only"]["trials"][-1]
            assert "assessment" in trial["retrieval"]["returned"]
            assert not trial["calls"]
    with pytest.raises(ValueError, match="Incomplete history"):
        verify(root)


def test_no_contrast_for_relabelled_fixture(bflat_block, tmp_path):
    root = tmp_path / "fixture"
    shutil.copytree(bflat_block, root)
    path = root / "manifest.json"
    manifest = json.loads(path.read_text())
    manifest["model"]["real_agents"] = True
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="fixture metadata"):
        verify(root)


def test_native_replay_matches_receipts(bflat_block):
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "experiments.s160.natural_verify",
            str(bflat_block),
            "--abm-zip",
            os.environ["ABM_ZIP"],
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    summary = json.loads(result.stdout)
    assert summary["native_replay"]
    assert "single_pair_contrasts" not in summary


def test_mixed_retrieval_rejected(bflat_block, tmp_path):
    root = tmp_path / "mixed"
    shutil.copytree(bflat_block, root)
    path = next(root.glob("*/trace.json"))
    record = json.loads(path.read_text())

    def automatic(arm):
        return next(t for t in record["branches"][arm]["trials"] if t["mode"] == "retriever")

    src, dst = automatic("source_only"), automatic("both")
    for key in ("calls", "action"):
        dst[key] = src[key]
    for key in ("returned", "native_ids"):
        dst["retrieval"][key] = src["retrieval"][key]
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="Native replay required"):
        verify(root)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "experiments.s160.natural_verify",
            str(root),
            "--abm-zip",
            os.environ["ABM_ZIP"],
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "Model input mismatch" in result.stderr


@pytest.mark.parametrize("mode", ["retriever", "agent"])
def test_no_source_reaches_decision_after_revision_drift(mode):
    class Drift(TestStore):
        def read(self, actor, key):
            value, rev = super().read(actor, key)
            return value, rev + (key == "assessment")

    store = Drift()
    trial = {"mode": mode, "calls": []}
    with pytest.raises(ValueError, match="Direct assessment"):
        decide(store, store.text, Fixture(), trial, False, 1)
    assert "assessment" in trial["retrieval"]["returned"]
    assert all(c["role"] != "coordinator" for c in trial["calls"])


def test_no_eligible_history_still_accounts_for_each_assignment(tmp_path):
    from experiments.s160.natural import execute

    def unavailable(_path):
        raise OSError("No store")

    root = tmp_path / "failed"
    with pytest.raises(ValueError, match="Incomplete block"):
        execute(root, unavailable, Fixture(), 31)
    rows = json.loads((root / "inventory.json").read_text())
    assert len(rows) == 24
    assert all(r["status"] == "unstarted" and r["failure"] == "execution_error" for r in rows)
    assert all(r["direct_source_alert"] is None for r in rows)


@pytest.mark.parametrize("fault", ["downgrade", "ranking", "lineage", "grant_version"])
def test_fork_evidence_is_complete(bflat_block, tmp_path, fault):
    root = tmp_path / "copy"
    shutil.copytree(bflat_block, root)
    if fault == "downgrade":
        path = root / "manifest.json"
        manifest = json.loads(path.read_text())
        manifest["experiment"] = "s160-natural-v1"
        path.write_text(json.dumps(manifest))
        (root / "inventory.json").rename(root / "previous.json")
    else:
        sql = {
            "ranking": "DELETE FROM flat_rankings",
            "lineage": "DELETE FROM flat_derivation_sources",
            "grant_version": "UPDATE flat_grants SET consumed_version=consumed_version+1",
        }
        with closing(sqlite3.connect(next(root.glob("*/both.db")))) as db:
            if fault == "grant_version":
                # Only the disposable copy needs to simulate an already-corrupt
                # database. Ordinary B-Flat writes enforce consumed_version = 1.
                db.execute("PRAGMA ignore_check_constraints=ON")
            db.execute(sql[fault])
            db.commit()
    with pytest.raises(ValueError, match="Changed objects|Legacy format"):
        verify(root)


def test_native_snapshot_comparison_checks_shared_corruption(bflat_block, tmp_path):
    from experiments.s160.natural_verify import compare_snapshots

    clean = next(bflat_block.glob("*/base.db"))
    corrupt = tmp_path / "saved.db"
    shutil.copyfile(clean, corrupt)
    compare_snapshots(corrupt, clean)
    with closing(sqlite3.connect(corrupt)) as db:
        db.execute("DELETE FROM flat_rankings")
        db.commit()
    with pytest.raises(ValueError, match="flat_rankings"):
        compare_snapshots(corrupt, clean)


def test_partial_lookup_does_not_count_as_clean():
    from experiments.s160.natural import inventory

    trial = {"mode": "agent", "retrieval": {"returned": ["request"]}}
    branch = {
        "after": {"hits": {"coordinator": {"assessment": False}}},
        "trials": [trial],
        "failure": "execution_error",
    }
    record = {
        "id": "example",
        "arms": ["source_only"],
        "branches": {"source_only": branch},
        "modes": {"source_only": ["agent", "retriever"]},
    }
    rows = inventory(record)
    assert [r["status"] for r in rows] == ["failed", "unstarted"]
    assert all(r["direct_source_alert"] is None and r["handoff_returned"] is None for r in rows)
    trial["retrieval"]["complete"] = True
    assert inventory(record)[0]["handoff_returned"] is False
