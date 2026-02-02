"""Compliance policy management module."""

from typing import TYPE_CHECKING

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from compliance_mas.core.memory import MemoryEntry


class CompliancePolicy(BaseModel):
    """Defines compliance rules and policies for memory operations."""

    allowed_tags: set[str] = Field(
        default_factory=set, description="Set of allowed compliance tags"
    )
    required_tags: set[str] = Field(
        default_factory=set, description="Set of required compliance tags"
    )
    blocked_patterns: list[str] = Field(
        default_factory=list, description="Patterns that are not allowed in memory content"
    )
    retention_days: int = Field(default=365, description="Maximum retention period in days")

    def check_compliance(self, entry: "MemoryEntry") -> bool:
        """
        Validate a memory entry against this policy.

        Args:
            entry: The memory entry to validate

        Returns:
            True if the entry is compliant, False otherwise
        """
        # Check required tags
        if self.required_tags and not self.required_tags.issubset(set(entry.compliance_tags)):
            return False

        # Check allowed tags (if specified)
        if self.allowed_tags:
            entry_tags = set(entry.compliance_tags)
            if not entry_tags.issubset(self.allowed_tags):
                return False

        # Check blocked patterns
        for pattern in self.blocked_patterns:
            if pattern.lower() in entry.content.lower():
                return False

        return True
