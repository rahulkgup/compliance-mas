"""RBAC policy loading and access checking for ComplianceMAS."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml  # type: ignore


@dataclass
class RBACPolicy:
    """Permissions granted to a single role within a domain."""

    role: str
    can_read: list[str] = field(default_factory=list)
    can_write: list[str] = field(default_factory=list)
    can_share: list[str] = field(default_factory=list)
    can_delete: list[str] = field(default_factory=list)


def load_policy(path: Path) -> dict[str, RBACPolicy]:
    """Load a domain YAML policy file and return a role-to-RBACPolicy mapping.

    Args:
        path: Path to a domain YAML policy file (e.g. ``healthcare.yml``).

    Returns:
        A dict mapping role name → RBACPolicy for every role defined in the file.

    Raises:
        FileNotFoundError: If the YAML file does not exist.
        ValueError: If the YAML structure is invalid or missing the ``roles`` key.
    """
    if not path.exists():
        raise FileNotFoundError(f"Policy file not found: {path}")

    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)

    if not isinstance(data, dict) or "roles" not in data:
        raise ValueError(f"Policy file must contain a top-level 'roles' mapping: {path}")

    roles_data = data["roles"]
    if not isinstance(roles_data, dict):
        raise ValueError(f"'roles' must be a mapping in: {path}")

    policies: dict[str, RBACPolicy] = {}
    for role_name, perms in roles_data.items():
        if not isinstance(perms, dict):
            raise ValueError(f"Permissions for role '{role_name}' must be a mapping in: {path}")
        policies[role_name] = RBACPolicy(
            role=role_name,
            can_read=list(perms.get("can_read", [])),
            can_write=list(perms.get("can_write", [])),
            can_share=list(perms.get("can_share", [])),
            can_delete=list(perms.get("can_delete", [])),
        )

    return policies


def check_access(policies: dict[str, RBACPolicy], role: str, operation: str) -> bool:
    """Check whether a role is permitted to perform an operation.

    ``operation`` is a string of the form ``"<verb>"`` or ``"<verb>_<scope>"``:
    - ``"read"`` / ``"read_private"`` / ``"read_shared"``
    - ``"write"`` / ``"write_private"`` / ``"write_shared"``
    - ``"share"`` / ``"share_shared"``
    - ``"delete"`` / ``"delete_private"`` / ``"delete_shared"``

    When no scope suffix is given, access is granted if the role has permission for
    **any** scope for that verb.

    Args:
        policies: Mapping returned by :func:`load_policy`.
        role: The role name to check.
        operation: The operation string (see above).

    Returns:
        ``True`` if access is granted, ``False`` otherwise (including unknown roles).
    """
    if role not in policies:
        return False

    policy = policies[role]

    # Split "delete_shared" → verb="delete", scope="shared"
    parts = operation.split("_", 1)
    verb = parts[0]
    scope: str | None = parts[1] if len(parts) == 2 else None

    attr_map: dict[str, list[str]] = {
        "read": policy.can_read,
        "write": policy.can_write,
        "share": policy.can_share,
        "delete": policy.can_delete,
    }

    allowed_scopes = attr_map.get(verb)
    if allowed_scopes is None:
        return False

    if scope is None:
        # Any scope is sufficient
        return len(allowed_scopes) > 0

    return scope in allowed_scopes
