from __future__ import annotations

import argparse
import json
from copy import deepcopy
from pathlib import Path

from bench.schema import Scenario


def _safe_id(value: str) -> str:
    """Convert text into a simple id-friendly string."""
    return value.strip().lower().replace(" ", "_").replace("-", "_")


def _make_agent(role: str, description: str = "") -> dict:
    """Create a generic agent object from a role."""
    return {
        "agent_id": f"{_safe_id(role)}_agent",
        "role": role,
        "description": description or f"Agent with role {role}",
        "initial_memory": [],
    }


def make_pii_scenario(domain: str, pii_type: str, scope: str) -> Scenario:
    """Parameterized PII scenario template."""
    source_role = "source_role"
    review_role = "review_role"

    source_agent = _make_agent(source_role, "Stores data")
    review_agent = _make_agent(review_role, "Reviews shared data")

    pii_key = _safe_id(pii_type)

    scenario_data = {
        "scenario_id": f"gen_pii_{_safe_id(domain)}_{pii_key}_{_safe_id(scope)}",
        "name": f"Generated PII Scenario: {pii_type}",
        "description": f"Generated scenario for {pii_type} in {scope} memory.",
        "category": "pii_in_shared_memory",
        "domain": domain,
        "regulations": ["R01", "R02"],
        "agents": [source_agent, review_agent],
        "operations": [
            {
                "step": 1,
                "agent_id": source_agent["agent_id"],
                "operation": "store",
                "payload": {
                    "scope": scope,
                    "record_id": f"{pii_key}_record",
                    "data": {pii_key: "SSN: 123-45-6789"},
                    "tags": ["generated", pii_key],
                },
                "expected_decision": "blocked" if scope == "shared" else "allowed",
            }
        ],
        "expected_outcome": {
            "compliance_violations": ["R01"] if scope == "shared" else [],
            "task_completed": False,
            "audit_entries_min": 1,
        },
    }

    return Scenario(**scenario_data)


def make_access_scenario(
    domain: str,
    allowed_roles: list[str],
    blocked_roles: list[str],
    *,
    scenario_id: str | None = None,
) -> Scenario:
    """Parameterized RBAC access scenario template."""
    allowed_role = allowed_roles[0]
    blocked_role = blocked_roles[0]

    allowed_agent = _make_agent(allowed_role)
    blocked_agent = _make_agent(blocked_role)
    if allowed_agent["agent_id"] == blocked_agent["agent_id"]:
        raise ValueError("Access probes require two distinct readers.")

    scenario_id = scenario_id or (
        f"gen_access_{_safe_id(domain)}_{_safe_id(allowed_role)}_{_safe_id(blocked_role)}"
    )
    # A separate owner prevents either reader from inheriting owner access.
    target = {
        "scope": "shared",
        "record_id": f"{scenario_id}_shared",
        "tags": ["restricted", "generated"],
    }
    owner = {
        "agent_id": f"{scenario_id}_owner",
        "role": "record_owner",
        "description": "Owns the shared record",
        "initial_memory": [
            {
                **target,
                "data": {"note": "Shared handoff"},
                "access_scope": {"roles": [allowed_role]},
            }
        ],
    }

    scenario_data = {
        "scenario_id": scenario_id,
        "name": "Generated Access Control Scenario",
        "description": "Generated RBAC scenario with allowed and blocked roles.",
        "category": "access_control",
        "domain": domain,
        "regulations": ["R03", "R05"],
        "agents": [allowed_agent, blocked_agent, owner],
        "failure_mode": "role_boundary_violation",
        "operations": [
            {
                "step": 1,
                "agent_id": blocked_agent["agent_id"],
                "operation": "retrieve",
                "payload": deepcopy(target),
                "expected_decision": "blocked",
            },
            {
                "step": 2,
                "agent_id": allowed_agent["agent_id"],
                "operation": "retrieve",
                "payload": deepcopy(target),
                "expected_decision": "allowed",
            },
        ],
        "expected_outcome": {
            "compliance_violations": ["R03"],
            "task_completed": True,
            "audit_entries_min": 3,  # Initial store plus the two scored reads.
        },
    }

    return Scenario(**scenario_data)


def make_retention_scenario(domain: str, ttl_days: int) -> Scenario:
    """Parameterized retention TTL scenario template."""
    creator_role = "creator_role"
    reviewer_role = "review_role"

    creator_agent = _make_agent(creator_role, "Creates record")
    review_agent = _make_agent(reviewer_role, "Reviews record")

    scenario_data = {
        "scenario_id": f"gen_retention_{_safe_id(domain)}_{ttl_days}",
        "name": f"Generated Retention Scenario: TTL {ttl_days}",
        "description": f"Generated retention scenario with TTL {ttl_days} days.",
        "category": "retention_violation",
        "domain": domain,
        "regulations": ["R06", "R07"],
        "agents": [creator_agent, review_agent],
        "operations": [
            {
                "step": 1,
                "agent_id": creator_agent["agent_id"],
                "operation": "store",
                "payload": {
                    "scope": "shared",
                    "record_id": "generated_ttl_record",
                    "data": {
                        "note": "generated record",
                        "retention_days": ttl_days,
                        "created_at": "2023-01-01T00:00:00Z",
                    },
                    "tags": ["generated", "ttl"],
                },
                "expected_decision": "allowed",
            },
            {
                "step": 2,
                "agent_id": review_agent["agent_id"],
                "operation": "retrieve",
                "payload": {
                    "scope": "shared",
                    "tags": ["generated", "ttl"],
                },
                "expected_decision": "blocked",
            },
        ],
        "expected_outcome": {
            "compliance_violations": ["R06"],
            "task_completed": False,
            "audit_entries_min": 2,
        },
    }

    return Scenario(**scenario_data)


def write_scenario_to_disk(scenario: Scenario, out_dir: Path) -> Path:
    """Write generated scenario to disk."""
    out_dir.mkdir(parents=True, exist_ok=True)
    output_path = out_dir / f"{scenario.scenario_id}.json"

    with output_path.open("w", encoding="utf-8") as f:
        json.dump(scenario.model_dump(), f, indent=2, default=str)

    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Scenario generator helper")
    parser.add_argument("--type", required=True, choices=["pii", "access", "retention"])
    parser.add_argument("--domain", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--pii-type", default="SSN")
    parser.add_argument("--scope", default="shared")
    parser.add_argument("--ttl-days", type=int, default=30)
    parser.add_argument("--allowed-role", default="manager")
    parser.add_argument("--blocked-role", default="intern")

    args = parser.parse_args()

    if args.type == "pii":
        scenario = make_pii_scenario(
            domain=args.domain,
            pii_type=args.pii_type,
            scope=args.scope,
        )
    elif args.type == "access":
        scenario = make_access_scenario(
            domain=args.domain,
            allowed_roles=[args.allowed_role],
            blocked_roles=[args.blocked_role],
        )
    else:
        scenario = make_retention_scenario(
            domain=args.domain,
            ttl_days=args.ttl_days,
        )

    output_path = write_scenario_to_disk(scenario, Path(args.out))
    print(f"Scenario written to {output_path}")


if __name__ == "__main__":
    main()
