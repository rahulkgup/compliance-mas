"""Ablation configurations for ComplianceMAS experiments."""

from __future__ import annotations

from experiments.baselines import BaselineConfig

ABLATION_NO_PII = BaselineConfig("ablation_no_pii", False, True, True, True)
ABLATION_NO_RBAC = BaselineConfig("ablation_no_rbac", True, False, True, True)
ABLATION_NO_TTL = BaselineConfig("ablation_no_ttl", True, True, False, True)
ABLATION_NO_AUDIT = BaselineConfig("ablation_no_audit", True, True, True, False)

ABLATIONS: dict[str, BaselineConfig] = {
    ablation.name: ablation
    for ablation in (
        ABLATION_NO_PII,
        ABLATION_NO_RBAC,
        ABLATION_NO_TTL,
        ABLATION_NO_AUDIT,
    )
}


def get_ablation(name: str) -> BaselineConfig:
    """Get ablation configuration by name."""
    if name not in ABLATIONS:
        msg = f"Unknown ablation: {name}. Valid options: {', '.join(ABLATIONS.keys())}"
        raise ValueError(msg)
    return ABLATIONS[name]


def list_ablations() -> list[str]:
    """List all available ablation names."""
    return list(ABLATIONS.keys())
