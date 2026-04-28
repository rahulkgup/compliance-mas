"""Ablation experiment configurations for ComplianceMAS."""

from __future__ import annotations

from experiments.baselines import BaselineConfig

ABLATION_NO_PII = BaselineConfig(
    name="ablation_no_pii",
    enable_pii_check=False,
    enable_rbac=True,
    enable_ttl=True,
)

ABLATION_NO_RBAC = BaselineConfig(
    name="ablation_no_rbac",
    enable_pii_check=True,
    enable_rbac=False,
    enable_ttl=True,
)

ABLATION_NO_TTL = BaselineConfig(
    name="ablation_no_ttl",
    enable_pii_check=True,
    enable_rbac=True,
    enable_ttl=False,
)

ABLATIONS: dict[str, BaselineConfig] = {
    config.name: config
    for config in [
        ABLATION_NO_PII,
        ABLATION_NO_RBAC,
        ABLATION_NO_TTL,
    ]
}

__all__ = [
    "ABLATION_NO_PII",
    "ABLATION_NO_RBAC",
    "ABLATION_NO_TTL",
    "ABLATIONS",
]
