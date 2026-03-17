"""Agent abstractions and domain stubs."""

from .base import BaseAgent
from .financial import ComplianceAgent, FraudAgent
from .healthcare import PhysicianAgent, SchedulingAgent, TriageAgent
from .hr import RecruiterAgent, ScreeningAgent
from .legal import DocumentAgent, PrivilegeAgent

__all__ = [
    "BaseAgent",
    "ComplianceAgent",
    "DocumentAgent",
    "FraudAgent",
    "PhysicianAgent",
    "PrivilegeAgent",
    "RecruiterAgent",
    "SchedulingAgent",
    "ScreeningAgent",
    "TriageAgent",
]
