from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import yaml  # type: ignore

from compliancemas.memory.models import MemoryRecord


@dataclass
class RetentionPolicy:
    domain: str
    record_type: str  # e.g. "patient_record", "financial_transaction"
    max_retention_days: int
    auto_delete: bool = False


def load_retention_policies(path: Path) -> list[RetentionPolicy]:
    """Load retention policies from a YAML file."""
    if not path.exists():
        return []

    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)

    if not isinstance(data, dict) or "policies" not in data:
        return []

    policies: list[RetentionPolicy] = []
    for p_data in data["policies"]:
        policies.append(
            RetentionPolicy(
                domain=p_data.get("domain", ""),
                record_type=p_data.get("record_type", ""),
                max_retention_days=p_data.get("max_retention_days", 0),
                auto_delete=p_data.get("auto_delete", False),
            )
        )
    return policies


class RetentionEnforcer:
    """
    Enforces domain-specific retention policies.
    """

    def __init__(self, policies: list[RetentionPolicy]) -> None:
        self.policies = policies

    def get_policy(self, domain: str, record_type: str) -> RetentionPolicy | None:
        """
        Returns the matching retention policy if one exists.
        """
        for policy in self.policies:
            if policy.domain == domain and policy.record_type == record_type:
                return policy
        return None

    def check_retention(self, record: MemoryRecord, domain: str) -> bool:
        """
        Returns True if record is within retention window.
        """
        record_type = (
            record.payload.get("record_type") if isinstance(record.payload, dict) else None
        )

        if record_type is None:
            return True

        policy = self.get_policy(domain, record_type)

        if policy is None:
            return True

        if not hasattr(record, "created_at"):
            return True

        max_age = timedelta(days=policy.max_retention_days)

        from datetime import UTC

        record_age = datetime.now(UTC) - record.created_at
        return not record_age > max_age
