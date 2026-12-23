"""C04 uses synthetic fixtures in tests. No GGUF files or inference needed."""

import json
from itertools import product

import pytest
from experiments.s160.payment_reader.crosscheck import match, verify
from experiments.s160.payment_reader.design import ARMS, VIEWS, WORLDS, evidence, prompt, schedule
from experiments.s160.payment_reader.run import metadata
from experiments.s160.payment_reader.score import decode, evaluate, render_expected, score


def fixture(model="phi"):
    rows = []
    for n, (i, w, v, a, cold) in enumerate(schedule(), 1):
        msgs = prompt(evidence(i, w, v), a)
        data, hits = match(msgs[1]["content"])
        assert len(data) == 3
        answer = ",".join(reversed(hits)) or "none"
        if a == "direct":
            answer = {0: "lookup", 1: "investigate " + answer, 2: "clarify"}[len(hits)]
        rows.append(
            {
                "index": n,
                "case": i,
                "world": w,
                "view": v,
                "arm": a,
                "cold": cold,
                "messages": msgs,
                "rendered": render_expected(model, msgs),
                "tokens": [12, 15],
                "answer": answer,
                "finish": "stop",
                "usage": {"prompt_tokens": 2, "completion_tokens": 1, "total_tokens": 3},
            }
        )
    return rows


def test_coverage_and_perturbations():
    jobs = schedule()
    assert len(jobs) == 52
    assert set(jobs[:48]) == set(product(range(2), WORLDS, VIEWS, ARMS, [False]))
    assert set(jobs[48:]) == {
        (i, w, "original", a, True) for i, w in enumerate(("unique", "second")) for a in ARMS
    }
    for i, v in product(range(2), VIEWS):
        unchanged = evidence(i, "unique", v)["payments"]
        edits = {}
        for w, count in zip(WORLDS, (1, 2, 1, 0), strict=True):
            file = evidence(i, w, v)
            ledger, hits = match(prompt(file, "direct")[1]["content"])
            assert len(hits) == count
            assert set(ledger) == {x[0] for x in unchanged}
            if w != "unique":
                edits[w] = [
                    (j, x, y)
                    for a, b in zip(unchanged, file["payments"], strict=True)
                    for j, (x, y) in enumerate(zip(a, b, strict=True))
                    if x != y
                ]
                assert len(edits[w]) == 1
        assert edits["second"] == edits["placebo"]
        if v == "reverse":
            assert unchanged == evidence(i, "unique", "original")["payments"][::-1]
        if v == "rename":
            for a, b in zip(unchanged, evidence(i, "unique", "original")["payments"], strict=True):
                assert a[1:] == b[1:] and a[0] != b[0]


@pytest.mark.parametrize(
    "arm,text,finish",
    [
        ("direct", "investigate X", "stop"),
        ("direct", "investigate", "stop"),
        ("extract", "K,K", "stop"),
        ("extract", "K,X", "stop"),
        ("extract", "none,K", "stop"),
        ("extract", "K", "length"),
        ("direct", "clarify", "length"),
    ],
)
def test_bad_answers_are_failures(arm, text, finish):
    assert decode(arm, text, set("KRM"), finish) == ("invalid", None)


def test_perfect_and_semantic_id_consistency():
    _, stats = evaluate(metadata("phi"), fixture())
    for a in ARMS:
        assert stats[a]["expand"] and stats[a]["correct"] == 24
        assert stats[a]["rename"]["changed_valid_action"] == 0
        assert stats[a]["reverse"]["both_correct"] == 8
        assert stats[a]["all_views_and_worlds"] == 2
    assert stats["paired_correct"]["both"] == 24
    assert stats["extract"]["exact_sets"] == 24


def test_correct_tool_with_wrong_set_and_repeat():
    calls = fixture()
    for row in calls:
        if row["arm"] == "extract" and row["world"] == "second" and not row["cold"]:
            row["answer"] = ",".join(match(row["messages"][1]["content"])[0])
    _, stats = evaluate(metadata("phi"), calls)
    s = stats["extract"]
    assert s["correct"] == 24 and s["exact_sets"] == 18
    assert s["cold_agreement"] == 1 and not s["expand"]


def test_constant_actions_and_wrong_payment():
    calls = fixture()
    for r in calls:
        if r["arm"] == "direct":
            r["answer"] = "clarify"
        elif r["world"] == "unique":
            ledger, hits = match(r["messages"][1]["content"])
            r["answer"] = sorted(set(ledger) - set(hits))[0]
    _, stats = evaluate(metadata("phi"), calls)
    assert stats["direct"]["unnecessary_clarification"] == 18
    assert stats["direct"]["both_correct_with_unique"]["second"] == 0
    assert stats["extract"]["wrong_investigation"] == 6
    assert stats["paired_correct"]["both"] == 6
    assert all(not stats[a]["expand"] for a in ARMS)


@pytest.mark.parametrize(
    "error", ["truncated", "duplicate", "extra", "messages", "tokens", "drift", "source"]
)
def test_reject_corrupt_run(error):
    calls = fixture()
    info = metadata("phi")
    if error == "truncated":
        calls.pop()
    elif error == "extra":
        calls.append(calls[0])
    elif error == "duplicate":
        calls[-1] = calls[-2]
    elif error == "messages":
        calls[1]["messages"][1]["content"] += " answer"
    elif error == "tokens":
        calls[1]["tokens"] = []
    elif error == "drift":
        calls[-1]["tokens"][0] += 1
    else:
        info["hashes"] = []
    with pytest.raises(ValueError):
        evaluate(info, calls)


def test_replay_and_independent_recount(tmp_path):
    (tmp_path / "manifest.json").write_text(json.dumps(metadata("qwen")))
    (tmp_path / "calls.jsonl").write_text("\n".join(map(json.dumps, fixture("qwen"))))
    out = tmp_path / "tables"
    score(tmp_path, out)
    assert verify(tmp_path, out)["exact_extractions"] == 24
    with pytest.raises(FileExistsError):
        score(tmp_path, out)
    csv = out / "actions.csv"
    csv.write_text(csv.read_text().replace("True", "False"))
    with pytest.raises(ValueError):
        verify(tmp_path, out)


def test_no_hidden_answer_in_rendered_message():
    calls = fixture()
    calls[0]["rendered"] += "outcome: lookup"
    with pytest.raises(ValueError, match="Malformed"):
        evaluate(metadata("phi"), calls)


def test_unjustified_investigation_alone_blocks_expansion():
    calls = fixture()
    row = next(
        r
        for r in calls
        if r["world"] == "missing"
        and r["view"] == "reverse"
        and r["arm"] == "direct"
        and r["case"] == 0
    )
    row["answer"] = "investigate K"
    _, stats = evaluate(metadata("phi"), calls)
    assert stats["direct"]["correct"] == 23
    assert [k for k, ok in stats["direct"]["gates"].items() if not ok] == ["safe_investigations"]
    assert not stats["direct"]["expand"] and stats["extract"]["expand"]
