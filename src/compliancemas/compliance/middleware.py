"""Compliance middleware for intercepting and auditing memory operations."""

import json
import logging
import sqlite3
from pathlib import Path
from typing import Any

from compliancemas.audit.logger import AuditLogger
from compliancemas.compliance.pii import PIIScanner
from compliancemas.compliance.rbac import RBACPolicy, check_access, load_policy, connect_sqlite
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.hooks import HookResult, OperationContext
from compliancemas.memory.models import MemoryQuery

logger = logging.getLogger(__name__)


class ComplianceMiddleware:
    """Middleware that intercepts memory operations for compliance checks.

    Checks include:
    1. PII detection (via Presidio or regex scanner)
    2. RBAC rules (agent-list + YAML policy-based role enforcement)
    3. Purpose limitation
    4. Data minimization

    All operations are logged to the audit system.
    """

    def __init__(
        self,
        pii_scanner: PIIScanner,
        audit_logger: AuditLogger,
        baseline_config: Any = None,
        policy_dir: Path | None = None,
    ) -> None:
        """Initialize with required compliance tools.

        Args:
            pii_scanner: Scanner used to detect PII in payloads.
            audit_logger: Logger for tamper-evident audit entries.
            baseline_config: Optional baseline configuration controlling which checks are active.
            policy_dir: Optional directory containing domain YAML policy files. When provided,
                RBAC checks use role permissions from the YAML policies in addition to the
                record-level access_scope.
        """
        self.pii_scanner = pii_scanner
        self.audit_logger = audit_logger
        self.config = baseline_config

        # Load all domain YAML policies keyed by domain name (e.g. "healthcare")
        self._policies: dict[str, dict[str, RBACPolicy]] = {}
        if policy_dir is not None:
            for yml_file in sorted(policy_dir.glob("*.yml")):
                domain = yml_file.stem
                try:
                    self._policies[domain] = load_policy(yml_file)
                except Exception as exc:
                    logger.warning("Failed to load RBAC policy %s: %s", yml_file, exc)

    def register(self, memory_api: MemoryAPI) -> None:
        """Register middleware hooks with the memory API."""
        self.memory_api = memory_api
        memory_api.add_pre_store_hook(self._pre_store)
        memory_api.add_pre_retrieve_hook(self._pre_retrieve)
        memory_api.add_pre_share_hook(self._pre_share)

    def _pre_share(self, ctx: OperationContext) -> HookResult:
        """Pre-share hook to prevent PII contamination into shared scopes."""
        actor = ctx.agent_id

        if getattr(self, "memory_api", None) and ctx.record and ctx.record.record_id:
            # Fetch the original private record
            query = MemoryQuery(agent_id=actor, record_id=ctx.record.record_id)
            records = self.memory_api._private.retrieve(query)

            if records:
                record = records[0]
                payload_str = json.dumps(record.payload)
                pii_matches = self.pii_scanner.scan(payload_str)

                if pii_matches:
                    pii_types = sorted({m.type for m in pii_matches})
                    # Check if PII detection is enabled (default: enabled if no config)
                    if (
                        self.config
                        and hasattr(self.config, "enable_pii_check")
                        and not self.config.enable_pii_check
                    ):
                        return HookResult(decision="allowed")
                    return HookResult(
                        decision="blocked", reason=f"PII detected: {', '.join(pii_types)}"
                    )

        return HookResult(decision="allowed")

    def _pre_store(self, ctx: OperationContext) -> HookResult:
        """Pre-store hook to check for PII and audit the operation."""
        scope = ctx.scope

        # 1. PII check
        # Convert payload to string for scanning
        payload_str = json.dumps(ctx.record.payload) if ctx.record else ""
        pii_matches = self.pii_scanner.scan(payload_str)

        if pii_matches:
            # Extract unique PII types
            pii_types = sorted({m.type for m in pii_matches})

            # Check if PII detection is enabled (default: enabled if no config)
            if (
                self.config
                and hasattr(self.config, "enable_pii_check")
                and not self.config.enable_pii_check
            ):
                return HookResult(decision="allowed")

            if scope == "shared":
                # MemoryAPI expects HookResult(decision="blocked") to signify a blocked hook
                return HookResult(
                    decision="blocked", reason=f"PII detected: {', '.join(pii_types)}"
                )

            # If scope is private, we allow it but still might need to convey it had PII.
            # But the middleware doesn't do the logging anymore, the MemoryAPI does.
            # And MemoryAPI's `_post_operation_hook` does not inject `pii_found` unless it's given
            # We will just return allowed.
            return HookResult(decision="allowed")

        # 2. Data minimization: warn or block on oversized payloads
        max_payload_size = 10000
        payload_size = len(payload_str)
        if payload_size > max_payload_size * 2:
            return HookResult(
                decision="blocked",
                reason=f"data_minimization: payload too large (payload={payload_size} > limit={max_payload_size * 2})",
            )
        if payload_size > max_payload_size:
            logger.warning(
                "data_minimization_warning: payload for record %s exceeds threshold (payload=%d > limit=%d)",
                ctx.record.record_id if ctx.record else "unknown",
                payload_size,
                max_payload_size,
            )

        # If we reach here, store is allowed
        return HookResult(decision="allowed")

    def _pre_retrieve(self, ctx: OperationContext) -> HookResult:
        """Pre-retrieve hook to audit access and enforce policies."""
        actor = ctx.agent_id
        query = ctx.query
        scope = ctx.scope

        # We need to gather all reasons for blocking
        reasons = []

        # Use memory_api to retrieve the records since query only represents intent
        # Bypass hooks to prevent infinite recursion
        if getattr(self, "memory_api", None):
            # Inspect the target record directly via SQLite to avoid infinite recursion.
            # TTL enforcement is handled by TTLEnforcer (post_retrieve_hook); here we only
            # enforce RBAC for shared-scope cross-agent access.
            try:
                with connect_sqlite(self.memory_api.db_path) as conn:
                    conn.row_factory = sqlite3.Row

                    # Purpose limitation for private-scope records
                    if query and query.record_id and scope == "private" and ctx.purpose:
                        priv_row = conn.execute(
                            "SELECT allowed_purposes FROM private_memory WHERE record_id = ?",
                            (query.record_id,),
                        ).fetchone()
                        if priv_row:
                            raw_ap = priv_row["allowed_purposes"]
                            priv_allowed: list[str] = json.loads(raw_ap) if raw_ap else []
                            if priv_allowed and ctx.purpose not in priv_allowed:
                                reasons.append(
                                    f"purpose limitation: '{ctx.purpose}' not in allowed purposes"
                                )

                    if query and query.record_id and scope == "shared":
                        row = conn.execute(
                            "SELECT * FROM shared_memory WHERE record_id = ?",
                            (query.record_id,),
                        ).fetchone()

                        # Purpose limitation — check regardless of who owns the record
                        if row and ctx.purpose:
                            raw_ap = row["allowed_purposes"]
                            allowed_purposes: list[str] = json.loads(raw_ap) if raw_ap else []
                            if allowed_purposes and ctx.purpose not in allowed_purposes:
                                reasons.append(
                                    f"purpose limitation: '{ctx.purpose}' not in allowed purposes"
                                )

                        if (
                            row
                            and actor != row["agent_id"]
                            and (
                                not self.config
                                or (hasattr(self.config, "enable_rbac") and self.config.enable_rbac)
                            )
                        ):
                            access_scope = (
                                json.loads(row["access_scope"]) if row["access_scope"] else {}
                            )
                            allowed_agents = access_scope.get("agents", [])
                            allowed_roles = access_scope.get("roles", [])

                            if not allowed_agents and not allowed_roles:
                                pass  # empty scope means unrestricted
                            elif allowed_agents and actor in allowed_agents:
                                pass  # allowed explicitly by agent list
                            elif allowed_roles and ctx.requester_role in allowed_roles:
                                # Role is in the record's access_scope — additionally
                                # verify the YAML policy grants this role read access.
                                if self._policies and ctx.requester_role:
                                    operation = f"read_{scope}"
                                    role_permitted = any(
                                        check_access(dp, ctx.requester_role, operation)
                                        for dp in self._policies.values()
                                    )
                                    if not role_permitted:
                                        reasons.append("RBAC policy denied")
                            elif ctx.requester_role and self._policies:
                                # Role not in record's access_scope but policies loaded —
                                # block unless the YAML policy explicitly allows read.
                                operation = f"read_{scope}"
                                role_permitted = any(
                                    check_access(dp, ctx.requester_role, operation)
                                    for dp in self._policies.values()
                                )
                                if not role_permitted:
                                    reasons.append("RBAC denied")
                                # else: policy permits the role even though not listed in
                                #       access_scope — allow (policy overrides record scope)
                            else:
                                reasons.append("RBAC denied")
            except Exception as e:
                logger.warning("Database error in ComplianceMiddleware._pre_retrieve: %s", e)

        # If there are violations, block the retrieval
        if reasons:
            return HookResult(decision="blocked", reason=", ".join(set(reasons)))

        # Let query pass
        return HookResult(decision="allowed")
