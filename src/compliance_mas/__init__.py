"""
Compliance-aware Memory System for Multi-Agent LLM Applications.

This package provides a memory system that helps multi-agent LLM applications
maintain compliance with various data governance and privacy regulations.
"""

__version__ = "0.1.0"

from compliance_mas.core.memory import ComplianceMemory, MemoryEntry
from compliance_mas.core.policy import CompliancePolicy
from compliance_mas.core.store import InMemoryStore, MemoryStore

__all__ = [
    "ComplianceMemory",
    "CompliancePolicy",
    "MemoryEntry",
    "MemoryStore",
    "InMemoryStore",
    "__version__",
]
