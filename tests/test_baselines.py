"""Tests for baseline configurations."""

import pytest
from experiments.ablations import (
    ABLATION_NO_AUDIT,
    ABLATION_NO_PII,
    ABLATION_NO_RBAC,
    ABLATION_NO_TTL,
)
from experiments.baselines import (
    BASELINE_FULL,
    BASELINE_NONE,
    BASELINE_RBAC,
    BASELINES,
    get_baseline,
    list_baselines,
)


def test_baseline_none():
    """Test BASELINE_NONE configuration."""
    assert BASELINE_NONE.name == "none"
    assert BASELINE_NONE.enable_pii_check is False
    assert BASELINE_NONE.enable_rbac is False
    assert BASELINE_NONE.enable_ttl is False
    assert BASELINE_NONE.enable_audit is True


def test_baseline_rbac():
    """Test BASELINE_RBAC configuration."""
    assert BASELINE_RBAC.name == "rbac"
    assert BASELINE_RBAC.enable_pii_check is False
    assert BASELINE_RBAC.enable_rbac is True
    assert BASELINE_RBAC.enable_ttl is False
    assert BASELINE_RBAC.enable_audit is True


def test_baseline_full():
    """Test BASELINE_FULL configuration."""
    assert BASELINE_FULL.name == "full"
    assert BASELINE_FULL.enable_pii_check is True
    assert BASELINE_FULL.enable_rbac is True
    assert BASELINE_FULL.enable_ttl is True
    assert BASELINE_FULL.enable_audit is True


def test_baselines_dict():
    """Test BASELINES dictionary contains all three configs."""
    assert len(BASELINES) == 3
    assert "none" in BASELINES
    assert "rbac" in BASELINES
    assert "full" in BASELINES
    assert BASELINES["none"] == BASELINE_NONE
    assert BASELINES["rbac"] == BASELINE_RBAC
    assert BASELINES["full"] == BASELINE_FULL


def test_get_baseline_valid():
    """Test get_baseline with valid names."""
    assert get_baseline("none") == BASELINE_NONE
    assert get_baseline("rbac") == BASELINE_RBAC
    assert get_baseline("full") == BASELINE_FULL


def test_get_baseline_invalid():
    """Test get_baseline with invalid name raises ValueError."""
    with pytest.raises(ValueError, match="Unknown baseline: invalid"):
        get_baseline("invalid")


def test_list_baselines():
    """Test list_baselines returns all baseline and ablation names."""
    baselines = list_baselines()
    assert len(baselines) == 7
    assert "none" in baselines
    assert "rbac" in baselines
    assert "full" in baselines
    assert "ablation_no_pii" in baselines
    assert "ablation_no_rbac" in baselines
    assert "ablation_no_ttl" in baselines
    assert "ablation_no_audit" in baselines


def test_get_baseline_ablation_variants():
    """Test get_baseline resolves all ablation variants."""
    assert get_baseline("ablation_no_pii") == ABLATION_NO_PII
    assert get_baseline("ablation_no_rbac") == ABLATION_NO_RBAC
    assert get_baseline("ablation_no_ttl") == ABLATION_NO_TTL
    assert get_baseline("ablation_no_audit") == ABLATION_NO_AUDIT
    assert ABLATION_NO_AUDIT.enable_audit is True
    assert ABLATION_NO_AUDIT.verify_audit_chain is False


def test_baseline_config_frozen():
    """Test BaselineConfig is immutable."""
    config = BASELINE_NONE
    with pytest.raises((AttributeError, TypeError)):
        config.enable_pii_check = True
