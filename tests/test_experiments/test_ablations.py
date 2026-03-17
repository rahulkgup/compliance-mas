"""Tests for experiment ablation configurations."""

from __future__ import annotations

import pytest
from experiments.ablations import (
    ABLATION_NO_AUDIT,
    ABLATION_NO_PII,
    ABLATION_NO_RBAC,
    ABLATION_NO_TTL,
    ABLATIONS,
    get_ablation,
    list_ablations,
)


@pytest.mark.parametrize(
    ("name", "enable_pii_check", "enable_rbac", "enable_ttl", "enable_audit"),
    [
        ("ablation_no_pii", False, True, True, True),
        ("ablation_no_rbac", True, False, True, True),
        ("ablation_no_ttl", True, True, False, True),
        ("ablation_no_audit", True, True, True, False),
    ],
)
def test_ablation_configs_have_expected_feature_flags(
    name: str,
    enable_pii_check: bool,
    enable_rbac: bool,
    enable_ttl: bool,
    enable_audit: bool,
) -> None:
    """Each ablation should disable exactly one compliance feature."""
    config = get_ablation(name)

    assert config.name == name
    assert config.enable_pii_check is enable_pii_check
    assert config.enable_rbac is enable_rbac
    assert config.enable_ttl is enable_ttl
    assert config.enable_audit is enable_audit


def test_ablations_registry_contains_all_variants() -> None:
    """The ablation registry should expose all four ablation configs."""
    assert ABLATIONS == {
        "ablation_no_pii": ABLATION_NO_PII,
        "ablation_no_rbac": ABLATION_NO_RBAC,
        "ablation_no_ttl": ABLATION_NO_TTL,
        "ablation_no_audit": ABLATION_NO_AUDIT,
    }


def test_list_ablations_returns_all_ablation_names() -> None:
    """list_ablations should match the ablation registry keys."""
    assert sorted(list_ablations()) == sorted(ABLATIONS)


def test_get_ablation_rejects_unknown_name() -> None:
    """Unknown ablation names should raise ValueError."""
    with pytest.raises(ValueError, match="Unknown ablation: invalid"):
        get_ablation("invalid")
