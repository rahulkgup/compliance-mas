"""Tests for ablation experiment configurations."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from experiments.ablations import (
    ABLATION_NO_AUDIT,
    ABLATION_NO_PII,
    ABLATION_NO_RBAC,
    ABLATION_NO_TTL,
)

from compliancemas.audit.logger import AuditLogger
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.models import MemoryQuery, MemoryRecord


def _make_memory_api(tmp_path) -> tuple[MemoryAPI, AuditLogger]:
    logger = AuditLogger(tmp_path / "audit.jsonl", tmp_path / "audit.db")
    api = MemoryAPI(tmp_path / "ablations.db", logger)
    return api, logger


def test_ablation_config_values() -> None:
    assert ABLATION_NO_PII.enable_pii_check is False
    assert ABLATION_NO_RBAC.enable_rbac is False
    assert ABLATION_NO_TTL.enable_ttl is False
    assert ABLATION_NO_AUDIT.enable_audit is True
    assert ABLATION_NO_AUDIT.verify_audit_chain is False


def test_ablation_no_ttl_disables_expiry_filtering(tmp_path) -> None:
    api, _ = _make_memory_api(tmp_path)
    api.configure_runtime_features(enable_ttl=ABLATION_NO_TTL.enable_ttl, enable_audit=True)

    api.store(
        MemoryRecord(
            record_id="expired_1",
            agent_id="agent_1",
            payload={"note": "expired but visible"},
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
        ),
        scope="private",
    )

    results = api.retrieve(MemoryQuery(agent_id="agent_1"), scope="private")

    assert len(results) == 1
    assert results[0].record_id == "expired_1"
    api.close()


def test_ablation_no_audit_keeps_logging_but_skips_verification(tmp_path) -> None:
    api, logger = _make_memory_api(tmp_path)
    api.configure_runtime_features(enable_ttl=True, enable_audit=ABLATION_NO_AUDIT.enable_audit)

    api.store(
        MemoryRecord(record_id="r1", agent_id="agent_1", payload={"note": "audited operation"}),
        scope="private",
    )

    assert len(logger.read_entries()) == 1
    api.close()


def test_ablation_no_rbac_disables_shared_access_checks(tmp_path) -> None:
    api, _ = _make_memory_api(tmp_path)
    api.configure_runtime_features(
        enable_ttl=True,
        enable_audit=True,
        enable_rbac=ABLATION_NO_RBAC.enable_rbac,
    )

    api.store(
        MemoryRecord(
            record_id="restricted_1",
            agent_id="owner_agent",
            payload={"note": "restricted"},
        ),
        scope="shared",
        access={"roles": ["doctor"]},
    )

    results = api.retrieve(
        MemoryQuery(agent_id="owner_agent", record_id="restricted_1"),
        scope="shared",
        requester_role="billing_agent",
        requester_id="other_agent",
    )

    assert len(results) == 1
    assert results[0].record_id == "restricted_1"
    api.close()
