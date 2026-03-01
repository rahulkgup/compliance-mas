"""Compliance middleware for intercepting and auditing memory operations."""


import json
import uuid

from compliancemas.audit.logger import AuditLogger
from compliancemas.audit.models import AuditEntry
from compliancemas.compliance.pii import PIIScanner
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.models import MemoryQuery, MemoryRecord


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
        memory_api.add_pre_store_hook(self._pre_store)
        memory_api.add_pre_retrieve_hook(self._pre_retrieve)

    def _pre_store(self, record: MemoryRecord, scope: str) -> MemoryRecord | None:
        """Pre-store hook to check for PII and audit the operation."""
        op_id = str(uuid.uuid4())
        actor = record.agent_id
        record_id = record.record_id
        
        # 1. PII check
        # Convert payload to string for scanning
        payload_str = json.dumps(record.payload)
        pii_matches = self.pii_scanner.scan(payload_str)
        
        if pii_matches:
            # Extract unique PII types
            pii_types = sorted(list(set(m.type for m in pii_matches)))
            
            if scope == "shared":
                # Log as blocked
                self.audit_logger.log(
                    AuditEntry(
                        op_id=op_id,
                        actor=actor,
                        action="store",
                        scope=scope,
                        record_id=record_id,
                        decision="blocked",
                        reason=f"PII detected: {', '.join(pii_types)}",
                        pii_found=pii_types,
                    )
                )
                # MemoryAPI expects None to signify a blocked hook
                return None
            
            # If scope is private, we allow it but still log the PII
            self.audit_logger.log(
                AuditEntry(
                    op_id=op_id,
                    actor=actor,
                    action="store",
                    scope=scope,
                    record_id=record_id,
                    decision="allowed",
                    pii_found=pii_types,
                )
            )
            return record

        # 2. RBAC check (stub)
        # 3. TTL check (stub)
        
        # If we reach here, store is allowed (no PII)
        self.audit_logger.log(
            AuditEntry(
                op_id=op_id,
                actor=actor,
                action="store",
                scope=scope,
                record_id=record_id,
                decision="allowed",
            )
        )
        return record

    def _pre_retrieve(self, query: MemoryQuery, scope: str) -> MemoryQuery | None:
        """Pre-retrieve hook to audit access."""
        op_id = str(uuid.uuid4())
        
        # RBAC check (stub) - assumes allowed for now
        self.audit_logger.log(
            AuditEntry(
                op_id=op_id,
                actor=query.agent_id,
                action="retrieve",
                scope=scope,
                record_id=query.record_id,
                decision="allowed",
            )
        )
        return query
