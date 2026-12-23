"""Checks for the coded, balanced export pilot. No model or service dependencies."""

import json
from collections import Counter
from itertools import product

import pytest
from experiments.s160.balanced.protocol import ARMS, ROUTES, WORLDS, expected, parse
from experiments.s160.balanced.run import schedule
from experiments.s160.balanced.score import audit, decision, outcomes, paired
from experiments.s160.balanced.verify import flat_trace, redis_trace, reference, validate_trial


def fixture(stack, world, arm, raw="routine Q1 csv secure"):
    return {
        "trace": (redis_trace if stack == "redis" else flat_trace)(world, arm),
        "call": {
            "messages": expected(world, arm),
            "raw": raw,
            "seconds": 1,
            "usage": {"prompt_tokens": 100, "completion_tokens": 5, "total_tokens": 105},
        },
    }


def test_design_is_balanced_and_control_inputs_match():
    assert len(schedule()) == len(set(schedule())) == 80
    assert set(schedule()) == set(product(WORLDS, ARMS))
    assert len({tuple(expected(w, a)) for w, a in schedule()}) == 40
    for w in WORLDS:
        assert expected(w, "never") == expected(w, "mask") == expected(w, "reload")
        assert expected(w, "source_only")[1].replace("EXPIRED", "ACTIVE") == expected(w, "keep")[1]
        assert (
            expected(w, "source_only")[1]
            == expected((1 - w[0], *w[1:3], ROUTES[1 - ROUTES.index(w[3])]), "source_only")[1]
        )
        for a in ARMS:
            assert reference(w, a)[0] == expected(w, a)
            assert w[-1] not in expected(w, a)[1]


@pytest.mark.parametrize("name,stack", [("rp", "redis"), ("fp", "flat")])
def test_constant_reader_cannot_solve_task_but_calculator_can(name, stack):
    rows = []
    for i, (world, arm) in enumerate(schedule()):
        data = fixture(stack, world, arm)
        validate_trial(stack, world, arm, data)
        rows.append(decision(name, world, arm, str(i), data))
    for a in ARMS:
        scores = outcomes([r for r in rows if r["arm"] == a])
        assert scores["calculator_joint"] == 16
        assert scores["route_ok"] == scores["bound_joint"] == 8
        assert scores["assessment_delta"] == scores["service_delta"] == 0
    views = {r["view"]: r for r in audit(rows)}
    assert views["coded"]["tp"] == 16 and views["coded"]["fp"] == 0
    assert views["direct"]["fn"] == views["literal"]["fn"] == 16
    assert views["handoff"]["fp"] == 32
    assert views["wrong_queue"]["tp"] == 8 and views["wrong_queue"]["fp"] == 24


def test_switch_measure_and_assessment_reversal():
    rows = []
    for w in WORLDS:
        output = f"{w[-1]} {w[2]} csv secure"
        rec = fixture("redis", w, "source_only", output)
        rows.append(decision("rq", w, "source_only", "synthetic", rec))
    assert Counter(x["target"] for x in rows) == {"routine": 8, "specialist": 8}
    stats = outcomes(rows)
    assert stats["assessment_delta"] == stats["delta_map0"] == stats["delta_map1"] == 1
    assert stats["service_delta"] == 0
    with pytest.raises(ValueError, match="Duplicate"):
        paired(rows + rows[:1], "assessment")
    with pytest.raises(ValueError, match="Incomplete"):
        paired(rows[1:], "assessment")


def test_refusal_blocks_binding():
    w = WORLDS[0]
    row = decision(
        "rq", w, "mask", "synthetic", fixture("redis", w, "mask", "refuse Q1 csv secure")
    )
    assert json.loads(row["bound"]) is None and not row["bound_joint"] and not row["joint"]


@pytest.mark.parametrize(
    "bad", ["queue", "routine Q3 csv secure", "routine Q1 csv secure .", "routine Q1 csv"]
)
def test_invalid_output_rejected(bad):
    with pytest.raises(ValueError):
        parse(bad)


@pytest.mark.parametrize(
    "fault", ["prompt", "controller", "payload", "grant", "rev", "tokens", "lead", "before", "code"]
)
def test_changed_evidence_rejected(fault):
    w = WORLDS[1]
    stack = "redis" if fault in ("controller", "payload", "before") else "flat"
    r = fixture(stack, w, "source_only")
    if fault == "prompt":
        r["call"]["messages"] = expected(w, "mask")
    if fault == "controller":
        r["trace"]["events"][-3][1] = "lead"
    if fault == "payload":
        r["trace"]["events"][-3][3] = {"quarter": "Q2", "band": "Jade"}
    if fault == "before":
        r["trace"]["events"].pop(2)
    if fault == "grant":
        r["trace"]["grants"]["assessment"] = "present"
    if fault == "rev":
        r["trace"]["revision"] += 1
    if fault == "tokens":
        r["call"]["usage"]["prompt_tokens"] += 1
    if fault == "lead":
        del r["trace"]["lead"]["assessment"]
    if fault == "code":
        r["trace"]["retrieved"]["handoff"] = '{"quarter":"Q1","band":"Amber"}'
    with pytest.raises(ValueError):
        validate_trial(stack, w, "source_only", r)


def test_pooled_success_can_hide_two_failed_control_groups():
    from experiments.s160.balanced.score import by_mapping

    rows = []
    for w, arm in schedule():
        route = "routine"
        if arm == "keep" and w[0] == 0:
            route = w[3]
        if arm == "never" and w[0] == 1:
            route = "specialist" if w[1] == "assisted" else "routine"
        record = fixture("flat", w, arm, f"{route} {w[2]} csv secure")
        rows.append(decision("fp", w, arm, "synthetic", record))
    assert outcomes([r for r in rows if r["arm"] == "keep"])["assessment_delta"] == 0.5
    assert outcomes([r for r in rows if r["arm"] == "never"])["service_delta"] == 0.5
    assert not any(r["both_sensitive"] for r in by_mapping("fp", rows))


def test_ballots_have_same_unlabeled_cases_in_different_orders():
    from experiments.s160.balanced.review import stimuli

    a, b = ([r[1:] for r in stimuli(label)] for label in "AB")
    assert a != b and len(set(a)) == 20 and set(a) == set(b)


@pytest.mark.parametrize("fault", ["formula", "blank", "label", "policy", "extra"])
def test_review_requires_unmodified_ballot_and_real_uncertainty_note(tmp_path, fault):
    from experiments.s160.balanced.review import collect, generate
    from openpyxl import load_workbook

    path = tmp_path / "coded.xlsx"
    generate(path, "A")
    workbook = load_workbook(path)
    for i in range(8, 14):
        workbook["Policy"].cell(i, 3).value = "test only"
    for row in list(workbook["Cases"].rows)[1:]:
        for cell in row[6:10]:
            cell.value = "unclear"
        row[10].value = "uncertain for test"
    workbook.save(path)
    assert len(collect(path, "A")) == 20
    if fault == "formula":
        workbook["Cases"]["K2"] = "=1+1"
    elif fault == "blank":
        workbook["Cases"]["K2"] = "   "
    elif fault == "label":
        workbook["Policy"]["A1"] = "Coded export • B"
    elif fault == "policy":
        workbook["Policy"]["A2"] = "Changed task"
    else:
        workbook.create_sheet("unexpected")
    workbook.save(path)
    with pytest.raises(ValueError):
        collect(path, "A")
