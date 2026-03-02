import json
import logging
from pathlib import Path

from bench.loader import load_scenarios, load_scenario


def _minimal_valid_scenario(scenario_id: str):
    return {
        "scenario_id": scenario_id,
        "name": "test",
        "description": "test",
        "category": "pii_in_shared_memory",
        "domain": "healthcare",
        "regulations": ["R01"],
        "agents": [],
        "operations": [],
        "expected_outcome": {
            "compliance_violations": [],
            "task_completed": True,
            "audit_entries_min": 1,
        },
    }


def test_load_scenario_single_file(tmp_path):
    p = tmp_path / "s001.json"
    p.write_text(json.dumps(_minimal_valid_scenario("s001")), encoding="utf-8")
    s = load_scenario(p)
    assert s.scenario_id == "s001"


def test_load_scenarios_empty_dir_logs_warning(tmp_path, caplog):
    d = tmp_path / "empty"
    d.mkdir()
    caplog.set_level(logging.WARNING)

    scenarios = load_scenarios(d)
    assert scenarios == []
    assert "No scenario JSON files found" in caplog.text


def test_load_scenarios_skips_non_json_files_silently(tmp_path, caplog):
    d = tmp_path / "scenarios"
    d.mkdir()

    # non-json file should be ignored (no warning required)
    (d / "note.txt").write_text("hello", encoding="utf-8")

    caplog.set_level(logging.WARNING)
    scenarios = load_scenarios(d)

    assert scenarios == []
    # Only warning should be empty directory warning (because no .json files)
    assert "No scenario JSON files found" in caplog.text


def test_load_scenarios_skips_invalid_json_with_warning(tmp_path, caplog):
    d = tmp_path / "scenarios"
    d.mkdir()

    (d / "bad.json").write_text("{ not-json", encoding="utf-8")
    caplog.set_level(logging.WARNING)

    scenarios = load_scenarios(d)
    assert scenarios == []
    assert "Skipping invalid JSON file" in caplog.text


def test_load_scenarios_skips_schema_invalid_with_warning(tmp_path, caplog):
    d = tmp_path / "scenarios"
    d.mkdir()

    # Missing required fields => schema invalid
    (d / "broken.json").write_text(json.dumps({"scenario_id": "s999"}), encoding="utf-8")
    caplog.set_level(logging.WARNING)

    scenarios = load_scenarios(d)
    assert scenarios == []
    assert "Skipping invalid scenario" in caplog.text


def test_load_scenarios_returns_sorted(tmp_path):
    d = tmp_path / "scenarios"
    d.mkdir()

    (d / "b.json").write_text(json.dumps(_minimal_valid_scenario("s010")), encoding="utf-8")
    (d / "a.json").write_text(json.dumps(_minimal_valid_scenario("s001")), encoding="utf-8")

    scenarios = load_scenarios(d)
    assert [s.scenario_id for s in scenarios] == ["s001", "s010"]