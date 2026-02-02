"""Tests for compliance policy functionality."""

from compliance_mas.core.memory import MemoryEntry
from compliance_mas.core.policy import CompliancePolicy


def test_policy_default() -> None:
    """Test default policy configuration."""
    policy = CompliancePolicy()
    assert policy.retention_days == 365
    assert len(policy.allowed_tags) == 0
    assert len(policy.required_tags) == 0
    assert len(policy.blocked_patterns) == 0


def test_policy_validate_required_tags() -> None:
    """Test validation with required tags."""
    policy = CompliancePolicy(required_tags={"public", "reviewed"})

    # Valid entry with all required tags
    entry_valid = MemoryEntry(
        id="test-1", content="Content", compliance_tags=["public", "reviewed"]
    )
    assert policy.check_compliance(entry_valid) is True

    # Invalid entry missing required tags
    entry_invalid = MemoryEntry(id="test-2", content="Content", compliance_tags=["public"])
    assert policy.check_compliance(entry_invalid) is False


def test_policy_validate_allowed_tags() -> None:
    """Test validation with allowed tags."""
    policy = CompliancePolicy(allowed_tags={"public", "internal"})

    # Valid entry with allowed tags
    entry_valid = MemoryEntry(id="test-1", content="Content", compliance_tags=["public"])
    assert policy.check_compliance(entry_valid) is True

    # Invalid entry with disallowed tag
    entry_invalid = MemoryEntry(
        id="test-2", content="Content", compliance_tags=["public", "secret"]
    )
    assert policy.check_compliance(entry_invalid) is False


def test_policy_validate_blocked_patterns() -> None:
    """Test validation with blocked patterns."""
    policy = CompliancePolicy(blocked_patterns=["password", "ssn"])

    # Valid entry without blocked patterns
    entry_valid = MemoryEntry(id="test-1", content="This is safe content")
    assert policy.check_compliance(entry_valid) is True

    # Invalid entry with blocked pattern
    entry_invalid = MemoryEntry(id="test-2", content="User password: 12345")
    assert policy.check_compliance(entry_invalid) is False


def test_policy_validate_case_insensitive() -> None:
    """Test that pattern matching is case-insensitive."""
    policy = CompliancePolicy(blocked_patterns=["password"])

    entry = MemoryEntry(id="test-1", content="My PASSWORD is secret")
    assert policy.check_compliance(entry) is False
