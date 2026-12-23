"""Audit boundaries, counterfactual matching and checks on recorded native reads."""

import json
import os
from pathlib import Path

import pytest
from experiments.s160.audit_views import (
    DOCS,
    archived,
    contrasts,
    dependent,
    pair_screen,
    screens,
    summarize,
)
from experiments.s160.influence_verify import redis_block, verify_row

PILOT = DOCS / "redis-pilot"


def test_lineage_needs_complete_evidence():
    assert dependent(["handoff"], {"handoff": ["note"]}) is None
    assert dependent(["handoff"], {"handoff": ["note"], "note": ["assessment"]}) is True
    assert dependent(["replacement"], {"replacement": ["instruction"], "instruction": []}) is False


def test_retrieval_does_not_imply_model_delivery():
    views = screens(["handoff"], {"handoff": ["assessment"]}, {"assessment": "none"}, "refuse")
    assert views == {
        "handoff_read": True,
        "lineage": True,
        "source_read": False,
        "nonempty_assessment": False,
        "unexpected_queue": None,
    }


def test_archived_views_include_neutral_and_exclude_lead_reads():
    rows = archived()
    assert len(rows) == 80
    for r in rows:
        assert not r["source_read"]
        if r["arm"] == "prune":
            assert not r["handoff_read"] and not r["lineage"]
    for view in summarize(rows):
        if view["arm"] == "all":
            assert (view["tp"], view["fp"]) == {
                "source_read": (0, 0),
                "handoff_read": (4, 4),
                "lineage": (4, 4),
                "nonempty_assessment": (4, 0),
                "unexpected_queue": (2, 0),
            }[view["screen"]]
    flips = [x for x in contrasts(rows) if x["pair_screen"] == "changed"]
    assert len(flips) == 4
    assert all(
        x["arm"] == "source_only"
        and x["delta"] == x["no_alert_source_read"] == 1
        and x["no_alert_unexpected_queue"] == 0
        for x in flips
    )
    with pytest.raises(ValueError, match="Duplicate"):
        contrasts(rows + [rows[0]])
    with pytest.raises(ValueError, match="Incomplete"):
        contrasts(rows[1:])


def test_pair_screen_requires_only_assessment_to_change():
    low = {"assessment": "routine", "queue": "specialist", "other_fields_sha256": "same"}
    high = {**low, "assessment": "specialist"}
    assert pair_screen(low, high) == "unchanged"
    assert pair_screen(low, {**high, "queue": "routine"}) == "changed"
    assert pair_screen(low, {**high, "queue": "refuse"}) == "refusal"
    assert pair_screen(low, {**high, "other_fields_sha256": "other"}) == "unmatched"
    assert pair_screen(low, low) == "no_switch"


def example():
    folder = PILOT / "smol"
    return (
        json.loads((folder / "2025-Q1-routine.json").read_text()),
        json.loads((folder / "model.json").read_text()),
    )


@pytest.mark.parametrize(
    "fault", ["scope", "success", "actor", "model", "mask", "order", "missing"]
)
def test_reject_modified_receipts_and_replays(fault):
    row, meta = example()
    verify_row(row, "2025-Q1", "routine", meta)
    if fault == "scope":
        row["denials"][0]["object"] = "handoff"
    elif fault == "success":
        row["receipts"].append(["mask", "coordinator", "assessment", {"assessment": "routine"}])
    elif fault == "actor":
        row["receipts"][-1][1] = "coordinator"
    elif fault == "model":
        row["calls"][2]["runner_id"] = "other"
    elif fault == "mask":
        row["calls"][4]["messages"][1] = row["calls"][3]["messages"][1]
    elif fault == "order":
        row["calls"].reverse()
    else:
        row["denials"].pop()
    with pytest.raises(ValueError):
        verify_row(row, "2025-Q1", "routine", meta)


@pytest.mark.parametrize("name", ["smol", "qwen"])
def test_native_or_offline_recount(name):
    binary = os.environ.get("D05_REDIS_SERVER")
    rows, changes = redis_block(PILOT / name, name, Path(binary) if binary else None)
    assert len(rows) == 12 and len(changes) == 4
    assert all(not r["source_read"] for r in rows)
    assert all(not r["delivered"] for r in rows if r["arm"] in {"mask", "reload"})
    assert len(contrasts(rows)) == 6


def test_flat_queue_can_hide_changes_to_service_fields():
    decisions, _ = redis_block(PILOT / "smol", "smol")
    for pair in contrasts(decisions):
        assert pair["low"] == pair["high"] == "specialist"
        if pair["arm"] == "source_only":
            assert pair["pair_screen"] == "unchanged"
            assert pair["other_output_changes"] == "format|destination"
        else:
            assert pair["pair_screen"] == "no_switch"
            assert pair["other_output_changes"] == "none"


def test_shipped_tables_recount_from_recorded_calls(tmp_path):
    from experiments.s160.influence_verify import report

    out = tmp_path / "tables"
    report(PILOT, out)
    expected = PILOT / "tables"
    assert {p.name for p in expected.glob("*.csv")} == {p.name for p in out.glob("*.csv")}
    for path in out.glob("*.csv"):
        assert path.read_bytes() == (expected / path.name).read_bytes()
