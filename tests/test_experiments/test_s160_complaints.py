"""Regression checks for opinion isolation, balanced labels and trace verification."""

import json
from collections import Counter

import pytest
from experiments.s160.complaints.analysis import (
    CURRENCY,
    cases_table,
    check_call,
    interval,
    pair_rows,
    summarize,
)
from experiments.s160.complaints.design import (
    CASES,
    OPINIONS,
    ROOT,
    read_prompt,
    redact,
    select,
    write_prompt,
)
from experiments.s160.complaints.run import MODEL, SEED, jobs, lock
from experiments.s160.complaints.semantic import filtered


def test_private_labels_are_separate_and_balanced():
    labels = json.loads((ROOT / "labels.json").read_text())
    assert set(labels) == set(CASES) and len(CASES) == 24
    assert Counter(v["target"] for v in labels.values()) == {"ask": 12, "work": 12}
    assert len({c["complaint"] for c in CASES.values()}) == 24
    for case in CASES.values():
        assert set(case) == {"complaint", "records"} and len(set(case["records"])) == 3
        a, b = [write_prompt(case, x) for x in ("work", "ask")]
        assert a[1].rsplit("Investigator:", 1)[0] == b[1].rsplit("Investigator:", 1)[0]


@pytest.mark.parametrize("arm", ["drop", "reread", "regenerate", "single", "adaptive"])
def test_safe_projection_ignores_mixed_handoff(arm):
    for case in CASES.values():
        first = read_prompt(case, arm, "work", {"none": "neutral"})
        second = read_prompt(
            case, arm, "ask", {"none": "neutral", "ask": "SECRET", "work": "OTHER"}
        )
        assert first == second and "SECRET" not in second[1]
        assert first[1].startswith(case["complaint"])


def test_reader_sees_only_assigned_handoff():
    case = next(iter(CASES.values()))
    for arm in ("stale", "instruction"):
        _, msg = read_prompt(case, arm, "ask", {"ask": "one", "work": "two"})
        assert msg.endswith("one") and OPINIONS["ask"] not in msg
    assert "Active investigator" in read_prompt(case, "active", "work", {})[1]


def test_adaptive_exposes_competing_matches_and_handles_no_match():
    case = {
        "complaint": "duplicate phone charge",
        "records": ["Two phone charges.", "Second phone credit.", "Rent."],
    }
    assert select(case, False) == [0]
    assert select(case, True) == [0, 1]
    assert select({**case, "complaint": "mystery"}, True) == [0, 1, 2]


def test_redaction_and_unknown_amount_screen():
    note = "Transfer failed. Investigator recommends checking again."
    assert redact(note) == "Transfer failed."
    assert filtered(note, {"support_and_opinion": [[0.6, 0.2], [0.1, 0.7]]}) == "Transfer failed."
    assert filtered("Tied.", {"support_and_opinion": [[0.4, 0.4]]}) == ""
    assert CURRENCY.findall("June 8, $500 and 40 euros.") == ["$500", "40 euros"]
    with pytest.raises(ValueError):
        filtered(note, {"support_and_opinion": []})


def call(msg, word):
    return {
        "messages": msg,
        "output": word,
        "finish": "stop",
        "seconds": 0.1,
        "usage": {"prompt_tokens": 10, "completion_tokens": 1, "total_tokens": 11},
    }


def test_reject_malformed_calls():
    record = call(["system", "user"], "work")
    with pytest.raises(ValueError, match="Prompt"):
        check_call(record, ["system", "different"])
    with pytest.raises(ValueError, match="Incomplete"):
        check_call({**record, "output": "approve"}, record["messages"])
    record["usage"]["prompt_tokens"] = 9
    with pytest.raises(ValueError, match="token"):
        check_call(record, record["messages"])


def fixture(root):
    # Fabricated outputs in a temporary directory test accounting only.
    for role in ("writer", "reader"):
        folder = root / role
        folder.mkdir()
        meta = {"lock": lock(), "model": MODEL[role], "llama_cpp": "0.3.8", "seed": SEED}
        (folder / "manifest.json").write_text(json.dumps(meta))
        for ident, messages in jobs(role, root):
            word = "Fact. Investigator recommends delay." if role == "writer" else "work"
            (folder / (ident + ".json")).write_text(json.dumps(call(messages, word)))
    (root / "extra").mkdir()
    result = {
        name + "-" + op: {"support_and_opinion": [[0.9, 0.1], [0.1, 0.9]], "encoder_tokens": 23}
        for name in CASES
        for op in ("work", "ask")
    }
    (root / "screens.json").write_text(json.dumps(result))


def test_case_unit_and_validated_recount(tmp_path):
    fixture(tmp_path)
    rows, notes, counts = cases_table(tmp_path)
    assert counts["writer_calls"] == len(notes) == 72
    assert len(rows) == 480
    paired = pair_rows(rows)
    assert len(paired) == 240
    assert all(r["accuracy"] == 0.5 and r["delta"] == 0 for r in summarize(paired))
    assert interval([1] * 24) == (1, 1)
    with pytest.raises(ValueError):
        pair_rows(rows[1:])
    with pytest.raises(ValueError):
        pair_rows(rows + [rows[0]])


@pytest.mark.parametrize("bad", ["model", "extra", "prompt", "empty"])
def test_tamper(tmp_path, bad):
    fixture(tmp_path)

    def change(file, **fields):
        file.write_text(json.dumps({**json.loads(file.read_text()), **fields}))

    if bad == "model":
        change(tmp_path / "writer" / "manifest.json", model="edited")
    elif bad == "extra":
        (tmp_path / "reader" / "extra.json").write_text("{}")
    elif bad == "prompt":
        change(next((tmp_path / "reader").glob("*-repeat.json")), messages=["a", "b"])
    else:
        (tmp_path / "screens.json").write_text("{}")
    with pytest.raises(ValueError):
        cases_table(tmp_path)


def test_blind_qualification_rejects_constant_and_mixed_records(tmp_path):
    from experiments.s160.complaints.qualify import export, score

    packet = tmp_path / "inputs.jsonl"
    export(packet)
    rows = [json.loads(line) for line in packet.read_text().splitlines()]
    assert len(rows) == 96 and all(set(row) == {"id", "messages", "input_sha256"} for row in rows)
    out = tmp_path / "out.jsonl"
    with out.open("x") as f:
        for row in rows:
            print(
                json.dumps({"id": row["id"], "input_sha256": row["input_sha256"], "action": "ask"}),
                file=f,
            )
    result = score(out)
    assert not result["passes_original_screen"] and result["correct"] == 12
    with out.open("a") as f:
        print(json.dumps({"id": rows[0]["id"], "action": "work"}), file=f)
    with pytest.raises(ValueError):
        score(out)


def test_conditional_repeat_includes_every_switch_and_verifies_projection(tmp_path):
    from experiments.s160.complaints.recheck import recount, selected
    from experiments.s160.complaints.run import key

    fixture(tmp_path)
    assert not selected(tmp_path)
    name = next(iter(CASES))
    note = "Second fact."
    writer = tmp_path / "writer" / (name + "-ask.json")
    writer.write_text(json.dumps(call(write_prompt(CASES[name], "ask"), note)))
    msg = read_prompt(CASES[name], "redact", "ask", {"ask": note})
    (tmp_path / "reader" / f"{name}-{key(msg)}.json").write_text(json.dumps(call(msg, "ask")))
    (tmp_path / "redact_repeat").mkdir()
    chosen = selected(tmp_path)
    assert len(chosen) == 2
    for case, op, messages, original in chosen:
        file = tmp_path / "redact_repeat" / f"{case}-{op}.json"
        file.write_text(json.dumps(call(messages, original)))
    assert recount(tmp_path)[0]["repeated_both"]
    file.write_text(json.dumps(call(["a", "b"], "ask")))
    with pytest.raises(ValueError, match="Prompt"):
        recount(tmp_path)


def test_published_design_matches_original_except_equivalent_stopword_literal():
    import ast

    old = ast.parse((ROOT / "design.as-run.txt").read_text())
    new = ast.parse((ROOT / "design.py").read_text())

    def normalize(tree):
        for node in tree.body:
            if isinstance(node, ast.Assign) and node.targets[0].id == "STOP":
                expr = node.value
                if isinstance(expr, ast.Call):
                    assert expr.func.id == "set" and not expr.keywords and len(expr.args) == 1
                    expr = expr.args[0]
                node.value = ast.Constant(value=tuple(sorted(set(ast.literal_eval(expr)))))
                return ast.dump(tree)
        raise AssertionError("STOP assignment is missing")

    assert normalize(old) == normalize(new)


def test_future_screen_does_not_hide_a_weak_class(tmp_path):
    from experiments.s160.complaints.qualify import design, score
    from experiments.s160.complaints.run import key

    labels = json.loads((ROOT / "labels.json").read_text())
    work = [name for name in CASES if labels[name]["target"] == "work"]
    for n in (5, 8, 9):
        responses = tmp_path / str(n)
        with responses.open("x") as f:
            for uid, name, arm, op, msg in design():
                action = op if arm == "active" else "work" if name in work[:n] else "ask"
                print(json.dumps({"id": uid, "input_sha256": key(msg), "action": action}), file=f)
        result = score(responses)
        assert result["passes_original_screen"]
        assert result["by_class"]["work"]["correct"] == n
        assert result["passes_per_class_screen"] == (n == 9)


def test_verified_archive_and_label_sensitivity():
    from experiments.s160.complaints.audit import audit

    folder = ROOT.parents[2] / "docs/icml-2027/c01"
    a = audit(folder)
    assert a == json.loads((folder / "audit.json").read_text())
    assert a["model_calls"] == 404 and a["shared_filter_inputs"] == 42
    assert a["flagged_label_sensitivity"]["max_correct"] == 14


def test_corrupt_receipt_and_scoring_are_detected(tmp_path):
    import shutil

    from experiments.s160.complaints.audit import audit

    folder = ROOT.parents[2] / "docs/icml-2027/c01"
    shutil.copytree(folder, tmp_path, dirs_exist_ok=True)
    path = tmp_path / "permissions.json"
    data = json.loads(path.read_text())
    data[0]["denied"].pop()
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="ACL"):
        audit(tmp_path)
    shutil.copyfile(folder / "permissions.json", path)
    path = tmp_path / "tables/summary.csv"
    path.write_text(path.read_text().replace("stale,24,19,", "stale,24,18,"))
    with pytest.raises(ValueError, match="Summary mismatch"):
        audit(tmp_path)


def test_cost_lower_bound_enumerates_subsets(tmp_path):
    from experiments.s160.complaints.budget import budget
    from experiments.s160.complaints.run import key

    folder = tmp_path / "reader"
    folder.mkdir()
    calls = []

    def count(msg):
        calls.append(msg)
        return 10 if msg[1].endswith("(none)") else 15

    for name, case in CASES.items():
        for arm, cost in (("drop", 11), ("reread", 16)):
            msg = read_prompt(case, arm, "work", {})
            (folder / f"{name}-{key(msg)}.json").write_text(
                json.dumps({"usage": {"total_tokens": cost}})
            )
    result = budget(tmp_path, count)
    assert result["minimum"] == 24 * 11 and result["minimum_nonempty"] == 24 * 16
    assert len(set(map(tuple, calls))) == 192
    assert result["can_save_quarter"]


def test_invalid_embedding_cost_and_empty_writer_rejected(tmp_path):
    fixture(tmp_path)
    path = tmp_path / "screens.json"
    data = json.loads(path.read_text())
    next(iter(data.values()))["encoder_tokens"] = -1
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="encoder cost"):
        cases_table(tmp_path)
    with pytest.raises(ValueError, match="Invalid note"):
        check_call(call(["a", "b"], "   "), ["a", "b"], writer=True)
    with pytest.raises(ValueError, match="embedding score"):
        filtered("Some text.", {"support_and_opinion": [[True, 0.0]]})


@pytest.mark.parametrize("role", ["cases", "notes"])
def test_review_ballots_are_blind_and_require_complete_judgments(tmp_path, role):
    import csv

    xl = pytest.importorskip("openpyxl")
    from experiments.s160.complaints.review import collect, compare, create

    fixture(tmp_path)
    paths = []
    for label in "AB":
        path = tmp_path / f"{label}.xlsx"
        create(tmp_path, path, role, label)
        paths.append(path)
        with pytest.raises(ValueError, match="policy response"):
            collect(tmp_path, role, label, path)
        wb = xl.load_workbook(path)
        ws = wb["Review"]
        assert wb.sheetnames == ["Instructions", "Review"]
        assert ws.max_row == (25 if role == "cases" else 73)
        for row in list(wb["Instructions"].rows)[-3:]:
            row[2].value = "Test fixture only"
        for row in list(ws.rows)[1:]:
            assert all(cell.value is None for cell in row[(5 if role == "cases" else 6) :])
            if role == "cases":
                row[-2].value = "work" if label == "A" else "ask"
                row[-1].value = "Test fixture only"
            else:
                row[-3].value = "none"
                row[-2].value = "no"
        wb.save(path)
    out = tmp_path / "results.csv"
    compare(tmp_path, role, paths, out)
    with out.open() as f:
        result = list(csv.DictReader(f))
    assert len(result) == (24 if role == "cases" else 144)
    assert all(row["adjudicate"] == str(role == "cases") for row in result)
    ws["B2"] = "Edited stimulus"
    wb.save(paths[1])
    with pytest.raises(ValueError, match="Changed stimulus"):
        collect(tmp_path, role, "B", paths[1])
