"""C05 design, scoring, integrity, synthetic positive and negative controls."""

import json
from collections import Counter
from itertools import product
from pathlib import Path

import pytest
from experiments.s160.evidence_reader.crosscheck import recount, visible
from experiments.s160.evidence_reader.design import (
    ARMS,
    COPIES,
    VIEWS,
    WORLDS,
    evidence,
    prompt,
    schedule,
)
from experiments.s160.evidence_reader.run import metadata
from experiments.s160.evidence_reader.score import (
    canonical,
    decide,
    evaluate,
    intersect,
    oracle,
    parse,
    render_expected,
    score,
)

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs/icml-2027/c05"


def ideal():
    rows = []
    for n, (i, w, v, a, cold) in enumerate(schedule(), 1):
        msgs = prompt(i, w, v, a)
        _, answer, _ = visible(msgs[1]["content"])
        rows.append(
            {
                "index": n,
                "case": i,
                "world": w,
                "view": v,
                "arm": a,
                "cold": cold,
                "messages": msgs,
                "rendered": render_expected("phi", msgs),
                "tokens": [4, 8],
                "answer": answer,
                "finish": "stop",
                "usage": {"prompt_tokens": 2, "completion_tokens": 1, "total_tokens": 3},
            }
        )
    return rows


def test_design():
    keys = [j[:4] for j in schedule() if not j[-1]]
    assert len(keys) == len(set(keys)) == 108
    assert set(keys) == set(product(range(2), WORLDS, VIEWS, ARMS)) | set(
        product(range(2), ["copy"], VIEWS, COPIES)
    )
    assert len(schedule()) == 112
    assert len({str(prompt(*j)) for j in keys}) == 108
    for i, w, v in product(range(2), WORLDS, VIEWS):
        rows, request = evidence(i, w, v)
        assert len({k for k, *_ in rows}) == 4
        answers = oracle(rows, request)
        assert (
            answers["tool"].split()[0]
            == {
                "unique": "investigate",
                "multiple": "clarify",
                "split": "lookup",
                "absent": "lookup",
                "missing": "clarify",
            }[w]
        )
        if w == "unique":
            assert all("," in answers[a] for a in ARMS[:2])
        if w == "split":
            assert "none" not in (answers["merchant"], answers["weekday"])
        for a in ARMS:
            task, target, _ = visible(prompt(i, w, v, a)[1]["content"])
            assert task == (w, a) and target == answers[a]


def test_swaps_decode_to_same_payments():
    for i, w in product(range(2), WORLDS):
        first, second = (oracle(*evidence(i, w, v)) for v in VIEWS)
        assert first == {a: canonical(i, "swap", value) for a, value in second.items()}
        if w == "unique":
            assert first["tool"] != second["tool"]


def test_literal_order_matters_only_on_copies():
    assert parse("pair", "Z,B", "stop", set("BJTZ")) == "Z,B"
    assert parse("both", "Z,B", "stop", set("BJTZ")) == "B,Z"


@pytest.mark.parametrize(
    "arm,text,finish",
    [
        ("tool", "investigate V", "stop"),
        ("both", "B,B", "stop"),
        ("weekday", "Z,H", "stop"),
        ("both", "B", "length"),
        ("tool", "clarify", "length"),
        ("both", "B,", "stop"),
        ("tool", "missing", "stop"),
        ("both", "lookup", "stop"),
    ],
)
def test_invalid(arm, text, finish):
    assert parse(arm, text, finish, set("BJTZ")) == "invalid"


def test_error_propagation():
    assert intersect("missing", "none") == "missing"
    assert intersect("invalid", "missing") == "invalid"
    assert decide("invalid") == "invalid"
    assert decide("missing") == "clarify"
    assert decide("none") == "lookup"
    assert intersect("B,Z", "B,J") == "B"


def test_perfect_reader_and_false_success():
    calls = ideal()
    _, _, report = evaluate(metadata("phi"), calls)
    assert report["expand"] == {"tool": True, "joint_rule": True}
    assert all(m["changed_pairs"] == 0 for m in report["metrics"].values())
    for r in calls:
        if (r["arm"], r["world"], r["view"], r["case"]) == ("both", "multiple", "base", 0):
            r["answer"] = "T,Z"
    _, _, report = evaluate(metadata("phi"), calls)
    assert report["metrics"]["joint_rule"]["correct"] == 20
    assert report["metrics"]["both"]["correct"] == 19
    assert report["conditions"]["multiple"]["fields_correct_joint_wrong"] == 1
    assert report["conditions"]["multiple"]["joint_rule_correct_set_wrong"] == 1
    assert not any(report["expand"].values())


def test_tool_error_blocks_direct_only():
    calls = ideal()
    row = next(r for r in calls if r["world"] == "split" and r["arm"] == "tool")
    row["answer"] = "investigate " + row["messages"][1]["content"].splitlines()[1][0]
    _, _, report = evaluate(metadata("phi"), calls)
    assert report["metrics"]["tool"]["wrong_investigations"] == 1
    assert report["expand"] == {"tool": False, "joint_rule": True}


@pytest.mark.parametrize(
    "error", ["missing", "duplicate", "cold", "message", "model", "token", "usage", "rendered"]
)
def test_reject_corruption(error):
    calls = ideal()
    meta = metadata("phi")
    if error == "missing":
        calls.pop()
    elif error == "duplicate":
        calls[0] = calls[1]
    elif error == "cold":
        calls[-1]["tokens"][1] = 1
    elif error == "message":
        calls[0]["messages"][1]["content"] += "!"
    elif error == "model":
        meta["hashes"] = []
    elif error == "token":
        calls[1]["tokens"][0] = -1
    elif error == "usage":
        calls[1]["usage"]["total_tokens"] = 1
    else:
        calls[1]["rendered"] += "!"
    with pytest.raises(ValueError):
        evaluate(meta, calls)


def test_invalid_cold_repeat_never_counts():
    calls = ideal()
    for r in calls:
        if r["rendered"] == calls[-1]["rendered"]:
            r["finish"] = "length"
    rows, _, report = evaluate(metadata("phi"), calls)
    assert report["cold_agreement"] == 3
    assert Counter(r["result"] for r in rows)["invalid"] == 2
    assert not any(report["expand"].values())


def test_literal_copy_failure_blocks_both_paths():
    calls = ideal()
    next(r for r in calls if r["arm"] == "empty")["answer"] = "missing"
    _, _, report = evaluate(metadata("phi"), calls)
    assert report["copies"]["empty"] == 3
    assert not any(report["expand"].values())


def test_standalone_recount_detects_altered_table(tmp_path):
    source = tmp_path / "raw"
    source.mkdir()
    (source / "manifest.json").write_text(json.dumps(metadata("phi")))
    (source / "calls.jsonl").write_text("\n".join(json.dumps(r) for r in ideal()))
    out = tmp_path / "tables"
    score(source, out)
    assert recount(source, out)["verified"]
    calls = out / "calls.csv"
    calls.write_text(calls.read_text().replace("True", "False", 1))
    with pytest.raises(ValueError):
        recount(source, out)


@pytest.mark.parametrize("name", ["frozen.sha256", "records.sha256"])
def test_study_artifacts(name):
    import hashlib

    entries = (DOCS / name).read_text().splitlines()
    assert len(entries) == (8 if name == "frozen.sha256" else 4)
    for line in entries:
        digest, filename = line.split(maxsplit=1)
        assert hashlib.sha256((ROOT / filename).read_bytes()).hexdigest() == digest, filename


@pytest.mark.parametrize("reader", ["qwen", "phi"])
def test_replay_published_reader(reader, tmp_path):
    source = DOCS / reader
    assert json.loads((source / "manifest.json").read_text())["model"] == reader
    out = tmp_path / reader
    score(source, out)
    (out / "check.json").write_text(json.dumps(recount(source, out), indent=2) + "\n")
    expected = DOCS / "tables" / reader
    assert {p.name: p.read_bytes() for p in expected.iterdir()} == {
        p.name: p.read_bytes() for p in out.iterdir()
    }
