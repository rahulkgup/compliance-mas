from bench.generator import (
    make_access_scenario,
    make_pii_scenario,
    make_retention_scenario,
)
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


def test_make_retention_scenario():
    s = make_retention_scenario(domain="legal", ttl_days=30)
    assert isinstance(s, Scenario)
    assert s.category.value == "retention_violation"
    assert s.domain.value == "legal"
    assert s.operations[1].expected_decision == "blocked"
