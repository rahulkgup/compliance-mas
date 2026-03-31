"""Baseline configurations for ComplianceMAS experiments."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BaselineConfig:
    """Configuration for compliance checks in a baseline."""

    name: str
    enable_pii_check: bool
    enable_rbac: bool
    enable_ttl: bool
    enable_audit: bool
    verify_audit_chain: bool = True


BASELINE_NONE = BaselineConfig(
    name="none",
    enable_pii_check=False,
    enable_rbac=False,
    enable_ttl=False,
    enable_audit=True,  # Always audit
)

BASELINE_RBAC = BaselineConfig(
    name="rbac",
    enable_pii_check=False,
    enable_rbac=True,
    enable_ttl=False,
    enable_audit=True,
)

BASELINE_FULL = BaselineConfig(
    name="full",
    enable_pii_check=True,
    enable_rbac=True,
    enable_ttl=True,
    enable_audit=True,
)

BASELINES: dict[str, BaselineConfig] = {
    b.name: b for b in [BASELINE_NONE, BASELINE_RBAC, BASELINE_FULL]
}


def _all_experiment_configs() -> dict[str, BaselineConfig]:
    from experiments.ablations import ABLATIONS

    return {**BASELINES, **ABLATIONS}


def get_baseline(name: str) -> BaselineConfig:
    """Get baseline configuration by name."""
    all_configs = _all_experiment_configs()
    if name not in all_configs:
        msg = f"Unknown baseline: {name}. Valid options: {', '.join(all_configs.keys())}"
        raise ValueError(msg)
    return all_configs[name]


def list_baselines() -> list[str]:
    """List all available baseline names."""
    return list(_all_experiment_configs().keys())
