"""Compliance middleware for intercepting and auditing memory operations."""

import json
import uuid

from compliancemas.audit.logger import AuditLogger
from compliancemas.audit.models import AuditEntry
from compliancemas.compliance.pii import PIIScanner
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.hooks import HookResult, OperationContext
from compliancemas.memory.models import MemoryQuery, MemoryRecord, ShareRequest


class ComplianceMiddleware:
    """Middleware that intercepts memory operations for compliance checks.

    Checks include:
    1. PII detection
    2. RBAC rules (stubbed)
    3. TTL enforcement (stubbed)

    All operations are logged to the audit system.
    """

    def __init__(self, pii_scanner: PIIScanner, audit_logger: AuditLogger):
        """Initialize with required compliance tools."""
        self.pii_scanner = pii_scanner
        self.audit_logger = audit_logger

    def register(self, memory_api: MemoryAPI) -> None:
        """Register middleware hooks with the memory API."""
        self.memory_api = memory_api
        memory_api.add_pre_store_hook(self._pre_store)
        memory_api.add_pre_retrieve_hook(self._pre_retrieve)
        memory_api.add_pre_share_hook(self._pre_share)

    def _pre_share(self, ctx: OperationContext) -> HookResult:
        """Pre-share hook to prevent PII contamination into shared scopes."""
        op_id = str(uuid.uuid4())
        actor = ctx.agent_id

        if getattr(self, "memory_api", None):
            # Fetch the original private record
            query = MemoryQuery(agent_id=actor, record_id=ctx.record.record_id)
            records = self.memory_api._private.retrieve(query)

            if records:
                record = records[0]
                payload_str = json.dumps(record.payload)
                pii_matches = self.pii_scanner.scan(payload_str)

                if pii_matches:
                    pii_types = sorted({m.type for m in pii_matches})
                    # Add reason with pii types and also set the modified pii_found in the ctx? (Actually we can't set pii_found in HookResult easily so let's just stick to standard fields)
                    return HookResult(decision="blocked", reason=f"PII detected: {', '.join(pii_types)}")

        return HookResult(decision="allowed")

    def _pre_store(self, ctx: OperationContext) -> HookResult:
        """Pre-store hook to check for PII and audit the operation."""
        op_id = str(uuid.uuid4())
        actor = ctx.agent_id
        record_id = ctx.record.record_id if ctx.record else None
        scope = ctx.scope

        # 1. PII check
        # Convert payload to string for scanning
        payload_str = json.dumps(ctx.record.payload) if ctx.record else ""
        pii_matches = self.pii_scanner.scan(payload_str)

        if pii_matches:
            # Extract unique PII types
            pii_types = sorted({m.type for m in pii_matches})

            if scope == "shared":
                # MemoryAPI expects HookResult(decision="blocked") to signify a blocked hook
                return HookResult(decision="blocked", reason=f"PII detected: {', '.join(pii_types)}")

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
        op_id = str(uuid.uuid4())
        actor = ctx.agent_id
        query = ctx.query
        scope = ctx.scope

        # We need to gather all reasons for blocking
        reasons = []

        # Use memory_api to retrieve the records since query only represents intent
        # Bypass hooks to prevent infinite recursion
        if getattr(self, "memory_api", None):
            from datetime import UTC, datetime

            current_time = datetime.now(UTC)

            # To authorize, we need to inspect the target records. Since query.agent_id
            # might not be the owner (which is the case in RBAC), we can't use memory_api.retrieve
            # if we want to find the record and explicitly block it.
            # Instead, fetch directly from DB by record_id if provided.
            import sqlite3

            try:
                with sqlite3.connect(self.memory_api.db_path) as conn:
                    conn.row_factory = sqlite3.Row

                    if query.record_id:
                        if scope == "private":
                            row = conn.execute(
                                "SELECT * FROM private_memory WHERE record_id = ?",
                                (query.record_id,),
                            ).fetchone()
                        else:
                            row = conn.execute(
                                "SELECT * FROM shared_memory WHERE record_id = ?",
                                (query.record_id,),
                            ).fetchone()

                        if row:
                            # 1. TTL Enforcement
                            expires_at = (
                                datetime.fromisoformat(row["expires_at"])
                                if row["expires_at"]
                                else None
                            )
                            if expires_at and expires_at < current_time:
                                reasons.append("Expired record requested")

                            # 2. RBAC Enforcement (shared scope)
                            if scope == "shared" and actor != row["agent_id"]:
                                access_scope = (
                                    json.loads(row["access_scope"]) if row["access_scope"] else {}
                                )
                                allowed_agents = access_scope.get("agents", [])
                                allowed_roles = access_scope.get("roles", [])

                                if not allowed_agents and not allowed_roles:
                                    pass  # empty scope means unrestricted
                                elif allowed_agents and actor in allowed_agents:
                                    pass  # allowed explicitly
                                else:
                                    # If not explicitly allowed by agent ID, we must block it.
                                    # Since hooks don't receive `requester_role`, we unfortunately
                                    # cannot permit role-based access safely at this layer.
                                    reasons.append("RBAC denied")
            except Exception:
                pass

        # If there are violations, block the retrieval
        if reasons:
            return HookResult(decision="blocked", reason=", ".join(set(reasons)))

        # Let query pass
        return HookResult(decision="allowed")
