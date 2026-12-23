"""Fixtures use invented token scores. No inference, human labels or external files."""

import json
from collections import Counter
from itertools import product
from pathlib import Path
from zipfile import ZipFile

import pytest
from experiments.s160.reader_diagnostic.analysis import by_case, controls, group, interval
from experiments.s160.reader_diagnostic.crosscheck import recount
from experiments.s160.reader_diagnostic.design import ARMS, WORLDS, coding, message, schedule
from experiments.s160.reader_diagnostic.patterns import classify
from experiments.s160.reader_diagnostic.run import metadata, prefix
from experiments.s160.reader_diagnostic.verify import parse, read, verify_stimuli


def test_matched_input_and_no_answer_key():
    verify_stimuli()
    positions = Counter()
    for i in range(12):
        for w in WORLDS:
            _, u = message(i, w, "original")
            shop, day = u.split()[5], u.split()[7]
            matches = [
                (shop + " " + day + " ") in line for line in u.split("File note: ")[1].split(". ")
            ]
            assert sum(matches) == (2 if w == "relevant" else 1)
            if w == "base":
                positions[i // 6, matches.index(True)] += 1
    assert set(positions.values()) == {2} and len(positions) == 6


def test_schedule_covers_factorial_once_and_cold_subset():
    jobs = schedule()
    assert len(jobs) == 360 and len(set(jobs)) == 360
    assert all(not t[-1] for t in jobs[:342]) and all(t[-1] for t in jobs[-18:])
    assert {(i, w, arm) for i, w, arm, cold in jobs if not cold and w in WORLDS} == set(
        product(range(12), WORLDS, ARMS)
    )
    for arm in ARMS:
        assert [w for _, w, a, r in jobs if a == arm and not r and w not in WORLDS] == [
            "work",
            "ask",
        ]
        assert {w for _, w, a, r in jobs if a == arm and r} == {"base", "relevant"}
        for v in ("work", "ask"):
            task, mapping, first = parse(message(0, v, arm)[1])
            assert task == v and tuple(mapping[x] for x in coding(arm)[1]) == ("work", "ask")
            if arm != "original":
                assert mapping[first] == ("ask" if arm.endswith("1") else "work")


def test_prefix_is_exact_and_recomputes_last_token():
    assert prefix([1, 2, 3], [1, 2, 4]) == 2
    assert prefix([1, 2, 3], [1, 2, 3]) == 2
    assert prefix([1, 2], [4, 2, 3]) == 0


def fixture(folder, behavior="correct"):
    (folder / "calls").mkdir()
    meta = metadata("qwen")
    with ZipFile(Path(__file__).resolve().parents[2] / "docs/icml-2027/c03/records.zip") as archive:
        tokenizer = json.loads(archive.read("qwen/manifest.json"))
    meta.update({k: tokenizer[k] for k in ("template", "ids")})
    (folder / "manifest.json").write_text(json.dumps(meta))
    for n, (i, w, arm, cold) in enumerate(schedule(), 1):
        text = message(i, w, arm)
        system, user = text
        codes, (work, ask) = coding(arm)
        correct = ask if w in ("relevant", "ask") else work
        first = ask if arm.endswith("1") else work
        chosen = {
            "correct": correct,
            "constant": codes[0],
            "first": first,
            "work": work,
            "reverse": ask if correct == work else work,
        }[behavior]
        row = {
            "index": n,
            "arm": arm,
            "world": w,
            "case": i,
            "messages": text,
            "cold": cold,
            "rendered": f"<|im_start|>system\n{system}<|im_end|>\n<|im_start|>user\n{user}<|im_end|>\n<|im_start|>assistant\n",
            "codes": codes,
            "chosen": chosen,
            "input": [50, 60],
            "shared": 0,
            "scores": {k: float(k == chosen) for k in codes},
            "seconds": 0.1,
        }
        (folder / "calls" / f"{n:03}.json").write_text(json.dumps(row))


@pytest.mark.parametrize(
    "behavior,effect,map_flip,order_flip,pattern",
    [
        ("correct", 1, 0, 0, "always_work"),
        ("constant", 0, 1, 0, "code_A"),
        ("first", 0, 0, 1, "first_listed"),
        ("work", 0, 0, 0, "always_work"),
        ("reverse", -1, 0, 0, "always_ask"),
    ],
)
def test_expected_diagnostics(tmp_path, behavior, effect, map_flip, order_flip, pattern):
    fixture(tmp_path, behavior)
    rows = read(tmp_path, "qwen")
    cases = by_case(rows)
    families = {
        name: group([r for r in cases if r["family"] == name], full=False)
        for name in ("original", "neutral", "literal")
    }
    stats = families["neutral"]
    assert stats["net_relevance"] == stats["evidence_delta"] == effect
    assert stats["placebo_flip"] == 0 and stats["mapping_flip"] == map_flip
    assert stats["order_flip"] == order_flip
    check = recount(tmp_path, {"families": families, "controls": controls(rows)})
    assert all(
        {"forward", "reverse", "always_work", "always_ask"} <= result["evidence"].keys()
        for result in check.values()
    )
    assert check["neutral"]["evidence"]["mapping"]["flips"] == 72 * map_flip
    assert check["neutral"]["evidence"]["order"]["flips"] == 72 * order_flip
    assert (
        classify(
            [
                r
                for r in rows
                if r["world"] == "base"
                and r["case"] == 0
                and not r["cold"]
                and r["arm"].startswith("neutral")
            ]
        )
        == pattern
    )


@pytest.mark.parametrize(
    "change",
    [
        "cold",
        "score",
        "prefix",
        "template",
        "job",
        "choice",
        "inventory",
        "repeat_input",
        "token_ids",
        "model_template",
    ],
)
def test_corruption_detected(tmp_path, change):
    fixture(tmp_path)
    path = tmp_path / "calls/360.json"
    row = json.loads(path.read_text())
    if change == "cold":
        row["cold"] = False
    elif change == "repeat_input":
        row["input"][0] += 1
    elif change in ("token_ids", "model_template"):
        manifest = tmp_path / "manifest.json"
        meta = json.loads(manifest.read_text())
        if change == "token_ids":
            ids = meta["ids"]
            ids["A"], ids["B"] = ids["B"], ids["A"]
        else:
            meta["template"] += "unexpected"
        manifest.write_text(json.dumps(meta))
    elif change == "score":
        row["scores"][row["chosen"]] = float("nan")
    elif change == "prefix":
        row["shared"] = 1
    elif change == "template":
        row["rendered"] += " extra"
    elif change == "job":
        row["case"] += 1
    elif change == "choice":
        row["chosen"] = "other"
    if change == "inventory":
        path.rename(tmp_path / "extra")
    else:
        path.write_text(json.dumps(row))
    with pytest.raises(ValueError):
        read(tmp_path, "qwen")


def test_case_bootstrap():
    assert interval([0.25] * 12) == [0.25, 0.25]


def test_identical_words_only_change_relevance_by_position():
    for i in range(12):
        for arm in ARMS:
            base, edited, sham = [message(i, v, arm)[1].split() for v in WORLDS]
            edits = [
                [(j, a, b) for j, (a, b) in enumerate(zip(base, other, strict=True)) if a != b]
                for other in (edited, sham)
            ]
            assert len(edits[0]) == len(edits[1]) == 1
            assert edits[0][0][1:] == edits[1][0][1:]
            assert edits[0][0][0] != edits[1][0][0]


def test_cold_disagreement_is_counted_but_never_rescored(tmp_path):
    fixture(tmp_path)
    rows = read(tmp_path, "qwen")
    ref = by_case(rows)
    arm = rows[-1]["arm"]
    rows[-1]["choice"] = "different"
    assert controls(rows)[arm]["cold_changed"] == 1
    assert by_case(rows) == ref
