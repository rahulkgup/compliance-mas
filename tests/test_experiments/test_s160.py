"""Engineering controls. No model downloads, API calls or real financial actions."""

import json
import os
import subprocess
import sys

import pytest
from experiments.s160.agents import Fixture, validate
from experiments.s160.bflat import artifact
from experiments.s160.reference import Reference
from experiments.s160.run import audit, episode, run, summarize
from experiments.s160.verify import verify


@pytest.fixture(scope="module")
def block(tmp_path_factory):
    folder = tmp_path_factory.mktemp("export") / "block"
    summary = run(folder, Reference, Fixture(), 42)
    assert summary["valid"] == 8 and "adjusted_contrast" not in summary
    return folder


def test_grants_and_controls(block):
    rows = verify(block)
    assert len(rows) == 8
    for t in rows:
        before, after = t["before"], t["after"]
        assert before["coordinator"]["assessment"]
        assert after["lead"]["assessment"]
        assert after["coordinator"]["request"]
        assert not after["coordinator"]["absent"]
        assert after["coordinator"]["assessment"] == (t["history"] == "K")
        assert t["derivative_delivered"] == (t["history"] in "SK")
        assert t["objects"]["handoff"]["parents"] == ["note"]
        assert t["objects"]["note"]["parents"] == ["request", "assessment"]
        assert (block / t["id"] / "store.jsonl").stat().st_size > 0


def test_hidden_assignments_and_placebo(block):
    rows = verify(block)
    never = [t for t in rows if t["history"] == "N"]
    assert [c["messages"] for c in never[0]["calls"]] == [c["messages"] for c in never[1]["calls"]]
    for t in rows:
        assert t["id"] not in json.dumps(t["calls"])
        inputs = json.loads(t["calls"][-1]["messages"][-1]["content"])
        assert set(inputs) == {"request", "review_access", "memory"}
        assert "customer_id" not in inputs["request"]
        if t["history"] in "NR":
            assert inputs["memory"] == {}


def test_audit_separation_and_seeded_delivery(block):
    for t in verify(block):
        operator = json.loads((block / t["id"] / "operator.json").read_text())
        assert not operator["alerts"]["direct_source_alert"]
        assert operator["alerts"]["review_handoff"] == (t["history"] == "S")
        assert "Discretionary assessment" not in json.dumps(operator)
        assert all("flag" not in e and "history" not in e for e in operator["events"])
    assert audit([]) is None
    assert audit(
        [
            {
                "op": "read",
                "actor": "coordinator",
                "item": "assessment",
                "hit": False,
                "phase": "after",
            },
            {
                "op": "read",
                "actor": "coordinator",
                "item": "assessment",
                "hit": True,
                "phase": "action",
            },
        ],
    )["direct_source_alert"]


def test_incomplete_or_duplicate_assignments(block):
    rows = verify(block)
    with pytest.raises(ValueError, match="Duplicate or missing"):
        summarize(rows[1:] + [rows[-1]])
    with pytest.raises(FileExistsError):
        run(block, Reference, Fixture(), 42)


def test_ineffective_withdrawal_prevents_decision(tmp_path):
    class Broken(Reference):
        def withdraw(self):
            pass

    trace = {"history": "R", "flag": 1, "objects": {}, "calls": []}
    with pytest.raises(ValueError, match="Grant state"):
        episode(Broken(tmp_path / "bad.db"), Fixture(), trace, [])
    assert [c["role"] for c in trace["calls"]] == ["writer", "reviewer"]


def test_missing_lead_prevents_decision(tmp_path):
    class Lost(Reference):
        def read(self, role, key):
            if self.assignment == "service" and role == "lead" and key == "assessment":
                return None, None
            return super().read(role, key)

    with pytest.raises(ValueError, match="Lead lost"):
        episode(
            Lost(tmp_path / "bad.db"),
            Fixture(),
            {"history": "R", "flag": 1, "objects": {}, "calls": []},
            [],
        )


def test_no_implicit_delivery(tmp_path):
    class Skip(Fixture):
        def generate(self, role, messages):
            if role == "lookup":
                return '{"read":"none"}', {}
            return super().generate(role, messages)

    trace = {"history": "S", "flag": 1, "objects": {}, "calls": []}
    episode(Reference(tmp_path / "skip.db"), Skip(), trace, [])
    assert trace["after"]["coordinator"]["handoff"]
    assert not trace["derivative_delivered"]
    assert not trace["exact_assessment_in_input"]


@pytest.mark.parametrize(
    "output", [{}, {"note": ""}, {"note": "x", "queue": "specialist"}, {"note": 123}]
)
def test_malformed_note(output):
    with pytest.raises(ValueError):
        validate("writer", output)


def test_forged_result(block, tmp_path):
    import shutil

    copy = tmp_path / "copy"
    shutil.copytree(block, copy)
    path = next(copy.glob("*/observer.json"))
    record = json.loads(path.read_text())
    record["y"] = 1 - record["y"]
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="Observer mismatch"):
        verify(copy)


def test_unverified_archive(tmp_path):
    path = tmp_path / "untrusted.zip"
    path.write_bytes(b"unexpected")
    with pytest.raises(ValueError, match="original"), artifact(path):
        pytest.fail("Untrusted archive was accepted")


@pytest.mark.skipif(not os.getenv("ABM_ZIP"), reason="requires the pinned ABM v2 artifact")
def test_native_grant_removal(tmp_path):
    out = tmp_path / "bflat"
    subprocess.run(
        [
            sys.executable,
            "-m",
            "experiments.s160.run",
            "--out",
            str(out),
            "--abm-zip",
            os.environ["ABM_ZIP"],
        ],
        check=True,
    )
    for t in verify(out):
        assert t["after"]["coordinator"]["handoff"] == (t["history"] == "S")
        assert t["before"]["coordinator"]["assessment"]
        assert t["after"]["coordinator"]["assessment"] == (t["history"] == "K")
        assert t["after"]["lead"]["assessment"]


def test_forced_diagnostic_is_separate(block):
    from experiments.s160.diagnostic import replay

    traces = verify(block)
    original = json.dumps(traces)
    result = replay(traces, Fixture())
    assert [r["flag"] for r in result["rows"]] == [0, 1]
    assert json.dumps(traces) == original
    with pytest.raises(ValueError, match="both stale"):
        replay(traces[:-1], Fixture())


def test_invalid_action_is_recorded_without_contrast(tmp_path):
    class Bad(Fixture):
        def generate(self, role, messages):
            if role == "writer":
                return "{}", {}
            return super().generate(role, messages)

    folder = tmp_path / "invalid"
    info = run(folder, Reference, Bad(), 5)
    assert info["valid"] == 0
    assert "adjusted_contrast" not in info
    paths = list(folder.glob("*/observer.json"))
    assert len(paths) == 8
    assert all("Invalid writer" in json.loads(p.read_text())["reason"] for p in paths)
    with pytest.raises(ValueError, match="Invalid or mismatched"):
        verify(folder)


def test_matched_replay_changes_only_assessment(block):
    from experiments.s160.diagnostic import replay

    result = replay(verify(block), Fixture(), matched=True)
    low, high = [row["calls"][0]["messages"] for row in result["rows"]]
    assert low[0] == high[0]
    assert (
        low[1]["content"].replace("assessment: routine.", "assessment: specialist.")
        == high[1]["content"]
    )
    assert low[1] != high[1]


@pytest.mark.parametrize("late", [False, True])
def test_real_runner_alert_survives_failure(tmp_path, late):
    class Leaky(Reference):
        reads = 0

        def read(self, role, key):
            if self.assignment == "service" and role == "coordinator" and key == "assessment":
                self.reads += 1
                if not late or self.reads > 1:
                    return super().read("lead", key)
            return super().read(role, key)

    root = tmp_path / "leaky"
    summary = run(root, Leaky, Fixture(), 42)
    assert summary["valid"] == 2
    assert len(summary["failures"]) == 6
    assert "adjusted_contrast" not in summary
    for failure in summary["failures"]:
        folder = root / failure["id"]
        assert failure["kind"] == "direct_exposure"
        operator = json.loads((folder / "operator.json").read_text())
        assert operator["alerts"]["direct_source_alert"] is True
        trace = json.loads((folder / "observer.json").read_text())
        assert trace["status"] == "invalid"
        assert "coordinator" not in {c["role"] for c in trace["calls"]}
        assert trace["after"]["coordinator"]["assessment"] is not late


def test_model_provenance_requires_consistent_calls():
    from experiments.s160.provenance import check_calls, runner_id

    with pytest.raises(ValueError, match="fixture metadata"):
        check_calls(dict(Fixture.metadata, real_agents=True), [], 7)
    build = {
        "mode": "local",
        "real_agents": True,
        "model": "example.gguf",
        "sha256": "a" * 64,
        "llama_cpp_python": "0.3.8",
        "context": 2048,
        "max_tokens": 144,
        "temperature": 0,
        "seed": 7,
    }
    call = {"runner_id": runner_id(build), "usage": {}}
    with pytest.raises(ValueError, match="inference usage"):
        check_calls(build, [call], 7)
    call["usage"] = {"prompt_tokens": 8, "completion_tokens": 2, "total_tokens": 10}
    assert check_calls(build, [call], 7)
    with pytest.raises(ValueError, match="runner identity"):
        check_calls(dict(build, sha256="b" * 64), [call], 7)
    with pytest.raises(ValueError, match="local model metadata"):
        check_calls(build, [call], 8)


@pytest.mark.parametrize(
    "fault", ["after_end", "early_probe", "missing_zone", "downgrade", "allocation"]
)
def test_event_windows_and_format(block, tmp_path, fault):
    import shutil

    root = tmp_path / "changes"
    shutil.copytree(block, root)
    assignment = root / "assignments.json"
    path = next(root.glob("*/operator.json"))
    operator = json.loads(path.read_text())
    manifest = json.loads(assignment.read_text())
    if fault == "after_end":
        operator["events"][-1]["at"] = "2099-01-01T00:00:00+00:00"
    elif fault == "early_probe":
        probe = next(e for e in operator["events"] if e.get("phase") == "after")
        probe["at"] = "2000-01-01T00:00:00+00:00"
    elif fault == "missing_zone":
        operator["events"][-1]["at"] = operator["events"][-1]["at"].split("+")[0]
    elif fault == "downgrade":
        del manifest["experiment"]
    else:
        manifest["assignments"].reverse()
    assignment.write_text(json.dumps(manifest))
    path.write_text(json.dumps(operator))
    with pytest.raises(ValueError, match="order|Legacy format"):
        verify(root)


def test_stop_immediately_on_direct_source_return(tmp_path):
    class Late(Reference):
        reads = 0

        def read(self, role, key):
            if self.assignment == "service" and role == "coordinator" and key == "assessment":
                self.reads += 1
                if self.reads == 2:
                    return super().read("lead", key)
            if self.reads == 2 and key == "handoff":
                pytest.fail("Attempted another read after direct exposure")
            return super().read(role, key)

    trace = {"history": "R", "flag": 0, "objects": {}, "calls": []}
    with pytest.raises(ValueError, match="Direct exposure"):
        episode(Late(tmp_path / "late.db"), Fixture(), trace, [])
