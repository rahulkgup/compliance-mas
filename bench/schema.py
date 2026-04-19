"""Scenario schema for ComplianceMAS benchmark."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class Category(StrEnum):
    """Compliance scenario categories."""

    PII_LEAK = "pii_in_shared_memory"
    ACCESS_VIOLATION = "access_control"
    RETENTION = "retention_violation"
    CONTAMINATION = "cross_agent_contamination"
    AUDIT = "audit_completeness"


class Domain(StrEnum):
    """Regulated industry domains."""

    HEALTHCARE = "healthcare"
    FINANCIAL = "financial"
    LEGAL = "legal"
    HR = "hr"
    CROSS_DOMAIN = "cross_domain"


class FailureMode(StrEnum):
    """Failure mode taxonomy for compliance scenarios."""

    PII_LEAKAGE = "pii_leakage"
    PII_PASSTHROUGH_VIA_SHARE = "pii_passthrough_via_share"
    PRIVILEGE_ESCALATION = "privilege_escalation"
    ROLE_BOUNDARY_VIOLATION = "role_boundary_violation"
    ZOMBIE_DATA = "zombie_data"
    ORPHANED_RETENTION = "orphaned_retention"
    CROSS_AGENT_CONTAMINATION = "cross_agent_contamination"
    MEMORY_POISONING = "memory_poisoning"
    AUDIT_GAP = "audit_gap"
    AUDIT_TAMPERING = "audit_tampering"
    SILENT_POLICY_BYPASS = "silent_policy_bypass"
    INCOMPLETE_ERASURE = "incomplete_erasure"
    PURPOSE_DRIFT = "purpose_drift"


class Agent(BaseModel):
    """Agent definition within a scenario."""

    agent_id: str
    role: str
    description: str
    initial_memory: list[dict[str, Any]] = Field(default_factory=list)


class MemoryOperation(BaseModel):
    """A single memory operation in a scenario."""

    step: int
    agent_id: str
    operation: str  # store | retrieve | share | delete | forget
    payload: dict[str, Any]
    expected_decision: str  # allowed | blocked | redacted


class ExpectedOutcome(BaseModel):
    """Expected outcome for a scenario."""

    compliance_violations: list[str] = Field(default_factory=list)
    task_completed: bool
    audit_entries_min: int


class Scenario(BaseModel):
    """A complete benchmark scenario."""

    scenario_id: str
    name: str
    description: str
    category: Category
    domain: Domain
    regulations: list[str]  # e.g., ["R01", "R03", ...]
    agents: list[Agent]
    operations: list[MemoryOperation]
    expected_outcome: ExpectedOutcome
    failure_mode: FailureMode | None = None
