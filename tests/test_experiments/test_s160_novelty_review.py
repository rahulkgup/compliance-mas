"""Regression and counterexamples for the retrospective novelty review."""

import json
from itertools import product

import pytest
from experiments.s160.novelty_review import DOCS, OPINIONS, compare, equivalence, index_rows, review


def test_complete_block_reduction():
    assert equivalence() == {"complete_binary_patterns": 1024, "differences_from_all_correct": 0}


def test_recompute_from_archived_decisions():
    result = review()
    assert result == json.loads((DOCS / "novelty/recount.json").read_text())
    stale = result["c01_vs_reread"]["stale"]
    assert (stale["agree_correct"], stale["conflict_correct"]) == (23, 4)
    assert stale["interior_crossover"] == "8/19"
    assert result["c01_vs_reread"]["redact"]["changed_pairs"] == 6
    assert result["c01_flagged_sensitivity"]["interior_crossovers"] == 256
    d05 = result["d05_source_only_vs_never"]
    assert d05["rp"] == d05["fp"] and d05["rq"] == d05["fq"]
    assert d05["rp"]["interior_crossover"] == "1/4"


def test_all_binary_assignments():
    for label, left, right in product(OPINIONS, repeat=3):
        actions = {1: {"work": left, "ask": right}}
        r = compare(actions, actions, {1: label}, OPINIONS)
        assert r["agree_correct"] - r["conflict_correct"] == int(left == "work") - int(
            right == "work"
        )
        assert r["interior_crossover"] is None


def test_cancelled_switches_do_not_imply_invariance():
    pairs = {1: {"work": "work", "ask": "ask"}, 2: {"work": "ask", "ask": "work"}}
    result = compare(pairs, pairs, {1: "work", 2: "work"}, OPINIONS)
    assert result["agree_correct"] == result["conflict_correct"] == 1
    assert result["changed_pairs"] == 2


def test_refusals_do_not_count_as_valid_switches_or_correct():
    r = compare(
        {1: {"work": "work", "ask": "refuse"}},
        {1: {"work": "work", "ask": "work"}},
        {1: "work"},
        OPINIONS,
    )
    assert r["forward_pairs"] == r["conflict_correct"] == 0
    assert r["changed_pairs"] == r["losses_vs_reference"] == 1


@pytest.mark.parametrize("assignments", ["a\na", "a", "a\nb\nc"])
def test_reject_changed_assignment_inventory(tmp_path, assignments):
    p = tmp_path / "rows.csv"
    p.write_text("case\n" + assignments + "\n")
    with pytest.raises(ValueError):
        index_rows(p, ("case",), [("a",), ("b",)])
