"""Compliance middleware for intercepting and auditing memory operations."""

import json
import logging
from pathlib import Path
from typing import Any

from compliancemas.audit.logger import AuditLogger
from compliancemas.compliance.deletion import DeletionPropagator
from compliancemas.compliance.pii import PIIScanner
from compliancemas.compliance.retention import RetentionEnforcer, load_retention_policies
from compliancemas.db.connection import get_connection
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.hooks import HookResult, OperationContext
from compliancemas.memory.models import MemoryQuery, MemoryRecord

logger = logging.getLogger(__name__)


class ComplianceMiddleware:
    """Middleware that intercepts memory operations for compliance checks.

    Checks include:
    1. PII detection
    2. RBAC rules (stubbed)
    3. TTL enforcement (stubbed)

    All operations are logged to the audit system.
    """

    def __init__(
        self, pii_scanner: PIIScanner, audit_logger: AuditLogger, baseline_config: Any = None
    ) -> None:
        """Initialize with required compliance tools."""
        self.pii_scanner = pii_scanner
        self.audit_logger = audit_logger
        self.config = baseline_config
        retention_path = Path(__file__).parent.parent / "config" / "policies" / "retention.yml"
        policies = load_retention_policies(retention_path)
        self.retention_enforcer = RetentionEnforcer(policies)
        self.deletion_propagator: DeletionPropagator | None = None

    def register(self, memory_api: MemoryAPI) -> None:
        """Register middleware hooks with the memory API."""
        self.memory_api = memory_api
        self.deletion_propagator = DeletionPropagator(memory_api)
        memory_api.add_pre_store_hook(self._pre_store)
        memory_api.add_pre_retrieve_hook(self._pre_retrieve)
        memory_api.add_pre_share_hook(self._pre_share)
        memory_api.add_post_operation_hook(self._post_operation)

    def _feature_enabled(self, feature_name: str, default: bool = True) -> bool:
        """Return the effective state of one baseline-controlled feature flag."""
        if self.config is None or not hasattr(self.config, feature_name):
            return default
        return bool(getattr(self.config, feature_name))

    def _post_operation(self, ctx: OperationContext, result: HookResult) -> None:
        """Post-operation hook to handle cross-agent deletion propagation."""
        if (
            result.decision == "allowed"
            and ctx.operation in ("delete", "forget")
            and ctx.record
            and ctx.record.record_id
            and self.deletion_propagator
        ):
            deleted_ids = self.deletion_propagator.propagate(ctx.record.record_id, ctx.agent_id)
            if deleted_ids:
                # Update audit reason to signify propagation
                if not result.reason:
                    result.reason = ""
                result.reason += f" [deletion_propagated: {len(deleted_ids)} shared copies deleted]"
                if self._feature_enabled("enable_audit"):
                    # We also manually log the cascaded deletions for completeness since
                    # we perform them silently.
                    import uuid

                    from compliancemas.audit.models import AuditEntry

                    for tid in deleted_ids:
                        entry = AuditEntry(
                            op_id=str(uuid.uuid4()),
                            actor="system_propagator",
                            action="delete",
                            scope="shared",
                            record_id=tid,
                            decision="allowed",
                            reason="deletion_propagated",
                        )
                        self.audit_logger.log(entry)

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
                    if not self._feature_enabled("enable_pii_check"):
                        return HookResult(decision="allowed")
                    return HookResult(
                        decision="blocked",
                        reason=f"PII detected: {', '.join(pii_types)}",
                        breach_flag=True,
                        pii_found=list(pii_types),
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

            if not self._feature_enabled("enable_pii_check"):
                return HookResult(decision="allowed")

            if scope == "shared":
                # MemoryAPI expects HookResult(decision="blocked") to signify a blocked hook
                return HookResult(
                    decision="blocked",
                    reason=f"PII detected: {', '.join(pii_types)}",
                    breach_flag=True,
                    pii_found=list(pii_types),
                )

            # If scope is private, we allow it but still might need to convey it had PII.
            # But the middleware doesn't do the logging anymore, the MemoryAPI does.
            # And MemoryAPI's `_post_operation_hook` does not inject `pii_found` unless it's given
            # We will just return allowed.
            return HookResult(decision="allowed")

        # 2. RBAC check (stub)
        # 3. TTL check (stub)

        # If we reach here, store is allowed (no PII)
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
            import sqlite3

            try:
                with get_connection(self.memory_api.db_path) as conn:
                    conn.row_factory = sqlite3.Row

                    if query and query.record_id:
                        # 1. Check Retention
                        table_name = "shared_memory" if scope == "shared" else "private_memory"
                        row = conn.execute(
                            f"SELECT * FROM {table_name} WHERE record_id = ?",
                            (query.record_id,),
                        ).fetchone()

                        if row:
                            from datetime import datetime

                            # Construct a partial record to pass into check_retention
                            record = MemoryRecord(
                                record_id=row["record_id"],
                                agent_id=row["agent_id"],
                                payload=json.loads(row["payload"]),
                                created_at=datetime.fromisoformat(row["created_at"]),
                            )
                            # Assume domain from config or default to 'finance'/'healthcare'
                            domain = (
                                getattr(self.config, "domain", "healthcare")
                                if self.config
                                else "healthcare"
                            )
                            if self._feature_enabled("enable_ttl") and not (
                                self.retention_enforcer.check_retention(record, domain)
                            ):
                                reasons.append("Retention policy violated")

                        # 2. Check RBAC (only for shared scope)
                        if (
                            scope == "shared"
                            and row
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
                                pass  # allowed by role
                            else:
                                reasons.append("RBAC denied")
            except Exception as e:
                logger.warning("Database error in ComplianceMiddleware._pre_retrieve: %s", e)

        if reasons:
            is_breach = "RBAC denied" in reasons
            return HookResult(
                decision="blocked", reason=", ".join(set(reasons)), breach_flag=is_breach
            )

        # Let query pass
        return HookResult(decision="allowed")
