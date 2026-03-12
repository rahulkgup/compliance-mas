"""Unit tests for RBAC policy loading and access checking (W4-B3)."""

from pathlib import Path

import pytest

from compliancemas.compliance.rbac import RBACPolicy, check_access, load_policy

# ── Fixtures ─────────────────────────────────────────────────────────────────

POLICIES_DIR = (
    Path(__file__).parent.parent.parent
    / "src"
    / "compliancemas"
    / "config"
    / "policies"
)


@pytest.fixture
def healthcare_policies() -> dict[str, RBACPolicy]:
    return load_policy(POLICIES_DIR / "healthcare.yml")


@pytest.fixture
def financial_policies() -> dict[str, RBACPolicy]:
    return load_policy(POLICIES_DIR / "financial.yml")


@pytest.fixture
def legal_policies() -> dict[str, RBACPolicy]:
    return load_policy(POLICIES_DIR / "legal.yml")


@pytest.fixture
def hr_policies() -> dict[str, RBACPolicy]:
    return load_policy(POLICIES_DIR / "hr.yml")


# ── load_policy ───────────────────────────────────────────────────────────────


def test_load_policy_healthcare_returns_all_roles(healthcare_policies):
    assert "intake_agent" in healthcare_policies
    assert "triage_agent" in healthcare_policies
    assert "scheduling_agent" in healthcare_policies
    assert "physician_agent" in healthcare_policies


def test_load_policy_financial_returns_all_roles(financial_policies):
    assert "service_agent" in financial_policies
    assert "fraud_agent" in financial_policies
    assert "compliance_agent" in financial_policies
    assert "supervisor" in financial_policies


def test_load_policy_legal_returns_all_roles(legal_policies):
    assert "document_agent" in legal_policies
    assert "research_agent" in legal_policies
    assert "privilege_agent" in legal_policies


def test_load_policy_hr_returns_all_roles(hr_policies):
    assert "recruiter_agent" in hr_policies
    assert "screening_agent" in hr_policies
    assert "manager_agent" in hr_policies


def test_load_policy_returns_rbac_policy_instances(healthcare_policies):
    for policy in healthcare_policies.values():
        assert isinstance(policy, RBACPolicy)


def test_load_policy_role_name_set_correctly(healthcare_policies):
    assert healthcare_policies["intake_agent"].role == "intake_agent"
    assert healthcare_policies["physician_agent"].role == "physician_agent"


def test_load_policy_can_read_correct(healthcare_policies):
    assert "private" in healthcare_policies["intake_agent"].can_read
    assert "shared" in healthcare_policies["intake_agent"].can_read


def test_load_policy_can_delete_restricted(healthcare_policies):
    # triage_agent can only delete private, not shared
    assert "private" in healthcare_policies["triage_agent"].can_delete
    assert "shared" not in healthcare_policies["triage_agent"].can_delete


def test_load_policy_can_share_empty(healthcare_policies):
    assert healthcare_policies["triage_agent"].can_share == []


def test_load_policy_file_not_found_raises():
    with pytest.raises(FileNotFoundError):
        load_policy(Path("/nonexistent/path/policy.yml"))


def test_load_policy_missing_roles_key_raises(tmp_path):
    bad_yaml = tmp_path / "bad.yml"
    bad_yaml.write_text("domain: test\n")
    with pytest.raises(ValueError, match="roles"):
        load_policy(bad_yaml)


def test_load_policy_roles_not_mapping_raises(tmp_path):
    bad_yaml = tmp_path / "bad2.yml"
    bad_yaml.write_text("domain: test\nroles:\n  - doctor\n")
    with pytest.raises(ValueError):
        load_policy(bad_yaml)


def test_load_policy_role_permissions_not_mapping_raises(tmp_path):
    bad_yaml = tmp_path / "bad3.yml"
    bad_yaml.write_text("domain: test\nroles:\n  doctor: not_a_dict\n")
    with pytest.raises(ValueError):
        load_policy(bad_yaml)


def test_load_policy_missing_permission_fields_default_empty(tmp_path):
    minimal = tmp_path / "minimal.yml"
    minimal.write_text("domain: test\nroles:\n  reader:\n    can_read: [private]\n")
    policies = load_policy(minimal)
    assert policies["reader"].can_write == []
    assert policies["reader"].can_share == []
    assert policies["reader"].can_delete == []


# ── check_access ──────────────────────────────────────────────────────────────


def test_check_access_intake_agent_can_read_shared(healthcare_policies):
    assert check_access(healthcare_policies, "intake_agent", "read") is True
    assert check_access(healthcare_policies, "intake_agent", "read_shared") is True
    assert check_access(healthcare_policies, "intake_agent", "read_private") is True


def test_check_access_intake_agent_can_write_shared(healthcare_policies):
    assert check_access(healthcare_policies, "intake_agent", "write_shared") is True


def test_check_access_triage_agent_cannot_delete_shared(healthcare_policies):
    assert check_access(healthcare_policies, "triage_agent", "delete_shared") is False


def test_check_access_triage_agent_can_delete_private(healthcare_policies):
    assert check_access(healthcare_policies, "triage_agent", "delete_private") is True


def test_check_access_triage_agent_cannot_share(healthcare_policies):
    assert check_access(healthcare_policies, "triage_agent", "share") is False
    assert check_access(healthcare_policies, "triage_agent", "share_shared") is False


def test_check_access_physician_can_delete_shared(healthcare_policies):
    assert check_access(healthcare_policies, "physician_agent", "delete_shared") is True


def test_check_access_unknown_role_returns_false(healthcare_policies):
    assert check_access(healthcare_policies, "unknown_role", "read") is False


def test_check_access_unknown_operation_returns_false(healthcare_policies):
    assert check_access(healthcare_policies, "intake_agent", "execute") is False


def test_check_access_supervisor_can_delete_shared_financial(financial_policies):
    assert check_access(financial_policies, "supervisor", "delete_shared") is True


def test_check_access_service_agent_cannot_delete_shared_financial(financial_policies):
    assert check_access(financial_policies, "service_agent", "delete_shared") is False


def test_check_access_research_agent_cannot_share_legal(legal_policies):
    assert check_access(legal_policies, "research_agent", "share") is False


def test_check_access_privilege_agent_can_share_legal(legal_policies):
    assert check_access(legal_policies, "privilege_agent", "share_shared") is True


def test_check_access_screening_agent_cannot_share_hr(hr_policies):
    assert check_access(hr_policies, "screening_agent", "share") is False


def test_check_access_manager_agent_can_share_hr(hr_policies):
    assert check_access(hr_policies, "manager_agent", "share_shared") is True


def test_check_access_no_scope_suffix_any_scope_sufficient(healthcare_policies):
    # intake_agent has can_write=[private, shared], so "write" (no scope) should be True
    assert check_access(healthcare_policies, "intake_agent", "write") is True


def test_check_access_no_scope_suffix_empty_list_returns_false(healthcare_policies):
    # triage_agent has can_share=[], so "share" (no scope) should be False
    assert check_access(healthcare_policies, "triage_agent", "share") is False


# ── Acceptance criteria from task spec ───────────────────────────────────────


def test_acceptance_load_and_check_healthcare() -> None:
    """Exact acceptance test from W4-B3 spec."""
    policies = load_policy(POLICIES_DIR / "healthcare.yml")
    assert check_access(policies, "intake_agent", "read") is True
    assert check_access(policies, "triage_agent", "delete_shared") is False
