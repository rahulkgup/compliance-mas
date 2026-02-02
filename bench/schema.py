"""Scenario schema for ComplianceMAS benchmark."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Category(str, Enum):
    """Compliance scenario categories."""

    PII_LEAK = "pii_in_shared_memory"
    ACCESS_VIOLATION = "access_control"
    RETENTION = "retention_violation"
    CONTAMINATION = "cross_agent_contamination"
    AUDIT = "audit_completeness"


class Domain(str, Enum):
    """Regulated industry domains."""

    HEALTHCARE = "healthcare"
    FINANCIAL = "financial"
    LEGAL = "legal"
    HR = "hr"
    CROSS_DOMAIN = "cross_domain"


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
