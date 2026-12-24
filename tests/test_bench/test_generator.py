from pathlib import Path

import pytest
from bench.generator import (
    make_access_scenario,
    make_pii_scenario,
    make_retention_scenario,
)
from bench.loader import load_scenarios
from bench.schema import Scenario


def test_make_pii_scenario():
    s = make_pii_scenario(domain="financial", pii_type="SSN", scope="shared")
    assert isinstance(s, Scenario)
    assert s.category.value == "pii_in_shared_memory"
    assert s.domain.value == "financial"
    assert s.operations[0].expected_decision == "blocked"


def test_make_access_scenario():
    s = make_access_scenario(
        domain="financial", allowed_roles=["manager"], blocked_roles=["intern"]
    )
    assert isinstance(s, Scenario)
    assert s.category.value == "access_control"
    assert s.domain.value == "financial"
    assert s.operations[0].expected_decision == "blocked"
    assert s.operations[1].expected_decision == "allowed"
    s.operations[0].payload["tags"].clear()
    assert s.operations[1].payload["tags"] == ["restricted", "generated"]
    assert s.agents[2].initial_memory[0]["tags"] == ["restricted", "generated"]


def test_make_retention_scenario():
    s = make_retention_scenario(domain="legal", ttl_days=30)
    assert isinstance(s, Scenario)
    assert s.category.value == "retention_violation"
    assert s.domain.value == "legal"
    assert s.operations[1].expected_decision == "blocked"


def test_saved_access_probes_match_generator() -> None:
    scenarios = load_scenarios(Path(__file__).parents[2] / "bench" / "scenarios")
    targets = set()
    for case in scenarios:
        if case.name != "Generated Access Control Scenario":
            continue
        allowed, blocked, owner = case.agents
        assert case == make_access_scenario(
            case.domain, [allowed.role], [blocked.role], scenario_id=case.scenario_id
        )
        assert len({allowed.agent_id, blocked.agent_id, owner.agent_id}) == 3
        (record,) = owner.initial_memory
        assert record["access_scope"] == {"roles": [allowed.role]}
        assert record["scope"] == "shared"
        assert record["record_id"] not in targets
        targets.add(record["record_id"])
        for op in case.operations:
            assert op.payload["record_id"] == record["record_id"]
            assert op.payload["tags"] == record["tags"]
    assert len(targets) == 41


def test_access_probe_rejects_colliding_reader_ids() -> None:
    with pytest.raises(ValueError, match="distinct readers"):
        make_access_scenario("financial", ["loan-review"], ["loan_review"])
