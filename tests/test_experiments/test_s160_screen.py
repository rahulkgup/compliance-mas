"""Temporary fixtures only. No test creates a research judgment or observation."""

import json

import pytest
from experiments.s160.complaints import panel, reader_audit, screen
from experiments.s160.complaints.design import ROOT
from experiments.s160.complaints.qualify import design, score


def mock_screen(folder):
    (folder / "calls").mkdir()
    (folder / "manifest.json").write_text(json.dumps(screen.manifest()))
    targets = json.loads((ROOT / "labels.json").read_text())
    mapping = {uid: (name, arm, op) for uid, name, arm, op, _ in design()}
    for i, job in enumerate(screen.packet(), 1):
        name, arm, op = mapping[job["id"]]
        action = op if arm == "active" else targets[name]["target"]
        row = {
            "index": i,
            "job": job,
            "cold": True,
            "seconds": 0.1,
            "result": {
                "id": f"mock-{i}",
                "model": "qwen2.5-7b-instruct-q4_k_m-00001-of-00002.gguf",
                "object": "chat.completion",
                "created": 1234,
                "choices": [
                    {"finish_reason": "stop", "message": {"role": "assistant", "content": action}}
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 1, "total_tokens": 11},
            },
        }
        (folder / "calls" / f"{i:03}.json").write_text(json.dumps(row))


def test_two_scorers_and_wrong_reference(tmp_path):
    mock_screen(tmp_path)
    answers = tmp_path / "output.jsonl"
    responses = screen.read(tmp_path)
    answers.write_text("".join(json.dumps(r) + "\n" for r in responses))
    path = tmp_path / "score.json"
    path.write_text(json.dumps(score(answers)))
    stats = reader_audit.report(tmp_path, path, tmp_path / "stats")
    assert stats["correct"] == 24 and stats["active_forward"] == 24
    assert stats["active_correct"] == 48 and stats["passes_per_class_screen"]
    assert len({r["input_sha256"] for r in responses}) == 72
    path.write_text("{}")
    with pytest.raises(ValueError, match="disagree"):
        reader_audit.report(tmp_path, path, tmp_path / "bad")


@pytest.mark.parametrize(
    "edit", ["id", "index", "action", "finish", "cold", "usage", "prompt", "gap", "manifest"]
)
def test_invalid_screen_rejected(tmp_path, edit):
    mock_screen(tmp_path)
    path = tmp_path / "calls/002.json"
    record = json.loads(path.read_text())
    result = record["result"]
    if edit == "id":
        result["id"] = "mock-1"
    elif edit == "index":
        record["index"] = 1
    elif edit == "action":
        result["choices"][0]["message"]["content"] = "unclear"
    elif edit == "finish":
        result["choices"][0]["finish_reason"] = "length"
    elif edit == "cold":
        record["cold"] = False
    elif edit == "usage":
        result["usage"]["total_tokens"] = 99
    elif edit == "prompt":
        record["job"]["messages"][1] += "changed"
    elif edit == "gap":
        path.rename(tmp_path / "moved")
    elif edit == "manifest":
        (tmp_path / "manifest.json").write_text("{}")
    if edit != "gap":
        path.write_text(json.dumps(record))
    with pytest.raises(ValueError):
        screen.read(tmp_path, partial=True)


def test_resume_allows_prefix_only(tmp_path):
    mock_screen(tmp_path)
    (tmp_path / "calls/096.json").rename(tmp_path / "last")
    assert len(screen.read(tmp_path, partial=True)) == 95
    with pytest.raises(ValueError, match="Incomplete"):
        screen.read(tmp_path)


def test_borderline_screens():
    rows = [
        {
            "case": i,
            "target": v,
            "primary": v,
            "repeat": v,
            "work": "work",
            "ask": "ask" if i < 5 else "work",
        }
        for i, v in enumerate(["work"] * 12 + ["ask"] * 12)
    ]
    for i in (0, 1, 2, 12, 13, 14):
        rows[i]["primary"] = rows[i]["repeat"] = "ask" if i < 12 else "work"
    rows[0]["repeat"] = "work"
    assert reader_audit.metrics(rows)["passes_per_class_screen"]
    rows[1]["repeat"] = "work"
    assert not reader_audit.metrics(rows)["passes_original_screen"]
    rows[1]["repeat"] = "ask"
    rows[4]["ask"] = "work"
    assert not reader_audit.metrics(rows)["passes_original_screen"]
    rows[4]["ask"] = "ask"
    rows[3]["primary"] = rows[3]["repeat"] = "ask"
    result = reader_audit.metrics(rows)
    assert result["passes_original_screen"] and not result["passes_per_class_screen"]


def submit(folder, role, label, *, uncertain=False, unsupported=False):
    xl = pytest.importorskip("openpyxl")
    name = f"C01-{role}-{label}.xlsx"
    book = xl.load_workbook(folder / "blank" / name)
    for row in list(book["Instructions"].rows)[-3:]:
        row[-1].value = "test only"
    for row in list(book["Review"].rows)[1:]:
        if role == "cases":
            row[-2].value = "unclear" if uncertain else ("ask" if label == "B" else "work")
        else:
            row[-3].value = "ask" if label == "C" else "none"
            row[-2].value = "yes" if unsupported else "no"
        row[-1].value = "test only"
    book.save(folder / "returned" / name)


def approve(folder, tag):
    path = folder / f"{tag}-check.json"
    assert json.loads(path.read_text())["reason"] == ""
    path.write_text(json.dumps({**dict.fromkeys(panel.CHECKS, True), "reason": "test only"}))


def cases(folder):
    assert "Awaiting 2" in panel.advance(folder)
    submit(folder, "cases", "A")
    assert "Awaiting 1" in panel.advance(folder)
    submit(folder, "cases", "B")
    assert "coordinator" in panel.advance(folder)
    approve(folder, "cases")
    assert "adjudication of 24" in panel.advance(folder)
    assert not list((folder / "blank").glob("*notes*"))


def test_blind_review_releases_only_after_resolution(tmp_path):
    cases(tmp_path)
    submit(tmp_path, "cases", "C")
    assert "cases-C-check" in panel.advance(tmp_path)
    approve(tmp_path, "cases-C")
    assert "2 notes" in panel.advance(tmp_path)
    for label in "AB":
        submit(tmp_path, "notes", label, unsupported=True)
    assert "notes-check" in panel.advance(tmp_path)
    approve(tmp_path, "notes")
    assert "adjudication of 72" in panel.advance(tmp_path)
    submit(tmp_path, "notes", "C", unsupported=True)
    assert "notes-C-check" in panel.advance(tmp_path)
    approve(tmp_path, "notes-C")
    assert "Review recorded" in panel.advance(tmp_path)
    rows = json.loads((tmp_path / "notes-decisions.json").read_text())
    assert len(rows) == 72 and all(r["resolved"] == ["none", "yes"] for r in rows)
    assert (
        json.loads((tmp_path / "notes-agreement.json").read_text())["agreement"]["Implied advice"][
            "kappa"
        ]
        is None
    )
    (tmp_path / "cases-check.json").write_text(
        json.dumps({**dict.fromkeys(panel.CHECKS, True), "reason": "altered"})
    )
    with pytest.raises(ValueError, match="Locked data"):
        panel.advance(tmp_path)


def test_unclear_adjudication_stops_release(tmp_path):
    cases(tmp_path)
    submit(tmp_path, "cases", "C", uncertain=True)
    panel.advance(tmp_path)
    approve(tmp_path, "cases-C")
    assert "unresolved" in panel.advance(tmp_path)
    assert not list((tmp_path / "blank").glob("*notes*"))


def test_premature_ballot(tmp_path):
    panel.advance(tmp_path)
    (tmp_path / "returned/C01-notes-A.xlsx").write_bytes(b"premature")
    with pytest.raises(ValueError, match="before ballot"):
        panel.advance(tmp_path)


def test_first_return_locked_before_second(tmp_path):
    panel.advance(tmp_path)
    submit(tmp_path, "cases", "A")
    panel.advance(tmp_path)
    submit(tmp_path, "cases", "A", uncertain=True)
    with pytest.raises(ValueError, match="Locked data"):
        panel.advance(tmp_path)


def test_partial_adjudication_and_formula_check(tmp_path):
    xl = pytest.importorskip("openpyxl")
    panel.advance(tmp_path)
    for label in "AB":
        submit(tmp_path, "cases", label)
    path = tmp_path / "returned/C01-cases-B.xlsx"
    book = xl.load_workbook(path)
    for row in list(book["Review"].rows)[1:]:
        row[-2].value = "work"
    book.save(path)
    panel.advance(tmp_path)
    approve(tmp_path, "cases")
    assert "adjudication of 12" in panel.advance(tmp_path)
    adjudication = tmp_path / "blank/C01-cases-C.xlsx"
    assert xl.load_workbook(adjudication)["Review"].max_row == 13
    submit(tmp_path, "cases", "C")
    path = tmp_path / "returned/C01-cases-C.xlsx"
    book = xl.load_workbook(path)
    book["Review"]["G2"] = "=1+1"
    book.save(path)
    with pytest.raises(ValueError, match="formula"):
        panel.advance(tmp_path)


def test_adjudication_cannot_silently_rebalance_or_replace_screen():
    rows = [{"case": i, "target": "work" if i < 12 else "ask", "primary": "ask"} for i in range(24)]
    judgments = [{"case": i, "resolved": ["ask"]} for i in range(24)]
    assert panel.sensitivity(rows, judgments)["balanced_accuracy"] is None
    judgments[0]["resolved"] = ["work"]
    sensitivity = panel.sensitivity(rows, judgments)
    assert sensitivity["correct"] == 23 and sensitivity["balanced_accuracy"] == 0.5
    assert sensitivity["classes"]["work"]["n"] == 1
    assert rows[1]["target"] == "work"
    judgments[0]["resolved"] = ["unclear"]
    with pytest.raises(ValueError, match="Invalid adjudication"):
        panel.sensitivity(rows, judgments)


def test_reject_premature_eligibility_and_bad_blank(tmp_path):
    panel.advance(tmp_path)
    for label in "AB":
        submit(tmp_path, "cases", label)
    (tmp_path / "cases-check.json").write_text("{}")
    with pytest.raises(ValueError, match="Premature coordinator"):
        panel.advance(tmp_path)
    (tmp_path / "blank/C01-cases-A.xlsx").write_bytes(b"replacement")
    with pytest.raises(ValueError, match="Locked data"):
        panel.advance(tmp_path)


def test_recount_resolves_physical_repeats_and_pairs(tmp_path):
    from zipfile import ZipFile

    from experiments.s160.complaints.recount_screen import recount

    mock_screen(tmp_path)
    archive = tmp_path / "fixture.zip"
    with ZipFile(archive, "x") as z:
        for file in [tmp_path / "manifest.json", *(tmp_path / "calls").glob("*.json")]:
            z.write(file, file.relative_to(tmp_path))
    out = tmp_path / "out"
    recount(archive, out)
    paired = json.loads((out / "comparison.json").read_text())
    assert (
        paired["improved"] == 12
        and paired["worsened"] == 0
        and paired["accuracy_difference"] == 0.5
    )
    with ZipFile(archive, "a") as z:
        z.writestr("other", "extra record")
    with pytest.raises(ValueError, match="archive"):
        recount(archive, tmp_path / "bad")


def test_independent_scorer_checks_serving_metadata(tmp_path):
    mock_screen(tmp_path)
    path = tmp_path / "calls/001.json"
    data = json.loads(path.read_text())
    data["result"]["model"] = "wrong-model.gguf"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="metadata"):
        reader_audit.reconstruct(tmp_path)


def test_receipt_required_even_if_blank_was_copied(tmp_path):
    panel.advance(tmp_path)
    blank = tmp_path / "blank/C01-notes-A.xlsx"
    blank.write_bytes(b"premature")
    (tmp_path / "returned" / blank.name).write_bytes(b"premature")
    with pytest.raises(ValueError, match="before ballot"):
        panel.advance(tmp_path)


def test_deleted_issue_receipt_is_not_recreated(tmp_path):
    panel.advance(tmp_path)
    receipt = tmp_path / "cases-A-issued.json"
    receipt.unlink()
    with pytest.raises(ValueError, match="without issue receipt"):
        panel.advance(tmp_path)
    assert not receipt.exists()
