"""Tests for baseline configurations."""

import pytest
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
    """Test list_baselines returns all baseline names."""
    baselines = list_baselines()
    assert len(baselines) == 3
    assert "none" in baselines
    assert "rbac" in baselines
    assert "full" in baselines


def test_baseline_config_frozen():
    """Test BaselineConfig is immutable."""
    config = BASELINE_NONE
    with pytest.raises((AttributeError, TypeError)):
        config.enable_pii_check = True
