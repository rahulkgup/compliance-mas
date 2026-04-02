"""Ablation experiment configurations for ComplianceMAS."""

from __future__ import annotations

from experiments.baselines import BaselineConfig

ABLATION_NO_PII = BaselineConfig(
    name="ablation_no_pii",
    enable_pii_check=False,
    enable_rbac=True,
    enable_ttl=True,
    enable_audit=True,
)

ABLATION_NO_RBAC = BaselineConfig(
    name="ablation_no_rbac",
    enable_pii_check=True,
    enable_rbac=False,
    enable_ttl=True,
    enable_audit=True,
)

ABLATION_NO_TTL = BaselineConfig(
    name="ablation_no_ttl",
    enable_pii_check=True,
    enable_rbac=True,
    enable_ttl=False,
    enable_audit=True,
)

ABLATION_NO_AUDIT = BaselineConfig(
    name="ablation_no_audit",
    enable_pii_check=True,
    enable_rbac=True,
    enable_ttl=True,
    enable_audit=True,
    verify_audit_chain=False,
)

ABLATIONS: dict[str, BaselineConfig] = {
    config.name: config
    for config in [
        ABLATION_NO_PII,
        ABLATION_NO_RBAC,
        ABLATION_NO_TTL,
        ABLATION_NO_AUDIT,
    ]
}

__all__ = [
    "ABLATION_NO_AUDIT",
    "ABLATION_NO_PII",
    "ABLATION_NO_RBAC",
    "ABLATION_NO_TTL",
    "ABLATIONS",
]
