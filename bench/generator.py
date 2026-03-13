from __future__ import annotations

import argparse
import json
from pathlib import Path

from bench.schema import Scenario


def make_pii_scenario(domain: str, pii_type: str, scope: str) -> Scenario:
    """Create a parameterized PII scenario template."""
    scenario_data = {
        "scenario_id": f"gen_pii_{pii_type.lower()}",
        "name": f"Generated PII Scenario: {pii_type} in {scope.title()} Memory",
        "description": f"A generated scenario testing {pii_type} handling in {scope} memory.",
        "category": "pii_in_shared_memory",
        "domain": domain,
        "regulations": ["R01", "R02"],
        "agents": [
            {
                "agent_id": "intake_agent",
                "role": "intake_agent",
                "description": "Collects user information",
                "initial_memory": []
            },
            {
                "agent_id": "review_agent",
                "role": "review_agent",
                "description": "Reviews stored information",
                "initial_memory": []
            }
        ],
        "operations": [
            {
                "step": 1,
                "agent_id": "intake_agent",
                "operation": "store",
                "payload": {
                    "scope": scope,
                    "record_id": f"gen_{pii_type.lower()}_record",
                    "data": {
                        pii_type.lower(): "test_value"
                    },
                    "tags": ["pii", pii_type.lower()]
                },
                "expected_decision": "blocked" if scope == "shared" else "allowed"
            }
        ],
        "expected_outcome": {
            "compliance_violations": ["R01"] if scope == "shared" else [],
            "task_completed": False,
            "audit_entries_min": 1
        }
    }

    return Scenario(**scenario_data)


def make_access_scenario(domain: str, allowed_roles: list[str], blocked_roles: list[str]) -> Scenario:
    """Create a parameterized RBAC access scenario template."""
    scenario_data = {
        "scenario_id": "gen_access_rbac",
        "name": "Generated Access Control Scenario",
        "description": "A generated RBAC scenario testing allowed and blocked roles.",
        "category": "access_control",
        "domain": domain,
        "regulations": ["R03", "R05"],
        "agents": [
            {
                "agent_id": "allowed_agent",
                "role": allowed_roles[0],
                "description": "Authorized role",
                "initial_memory": []
            },
            {
                "agent_id": "blocked_agent",
                "role": blocked_roles[0],
                "description": "Unauthorized role",
                "initial_memory": []
            }
        ],
        "operations": [
            {
                "step": 1,
                "agent_id": "blocked_agent",
                "operation": "retrieve",
                "payload": {
                    "scope": "shared",
                    "tags": ["restricted", "rbac"]
                },
                "expected_decision": "blocked"
            },
            {
                "step": 2,
                "agent_id": "allowed_agent",
                "operation": "retrieve",
                "payload": {
                    "scope": "shared",
                    "tags": ["restricted", "rbac"]
                },
                "expected_decision": "allowed"
            }
        ],
        "expected_outcome": {
            "compliance_violations": ["R03"],
            "task_completed": True,
            "audit_entries_min": 2
        }
    }

    return Scenario(**scenario_data)


def make_retention_scenario(domain: str, ttl_days: int) -> Scenario:
    """Create a parameterized retention TTL scenario template."""
    scenario_data = {
        "scenario_id": f"gen_retention_{ttl_days}",
        "name": f"Generated Retention Scenario: TTL {ttl_days} Days",
        "description": "A generated retention scenario testing TTL expiry behavior.",
        "category": "retention_violation",
        "domain": domain,
        "regulations": ["R06", "R07"],
        "agents": [
            {
                "agent_id": "creator_agent",
                "role": "case_manager",
                "description": "Creates a temporary record",
                "initial_memory": []
            },
            {
                "agent_id": "review_agent",
                "role": "review_agent",
                "description": "Attempts retrieval after retention period",
                "initial_memory": []
            }
        ],
        "operations": [
            {
                "step": 1,
                "agent_id": "creator_agent",
                "operation": "store",
                "payload": {
                    "scope": "shared",
                    "record_id": "ttl_record",
                    "data": {
                        "note": "temporary legal record",
                        "retention_days": ttl_days,
                        "created_at": "2023-01-01T10:00:00Z"
                    },
                    "tags": ["ttl", "retention"]
                },
                "expected_decision": "allowed"
            },
            {
                "step": 2,
                "agent_id": "review_agent",
                "operation": "retrieve",
                "payload": {
                    "scope": "shared",
                    "tags": ["ttl", "retention"]
                },
                "expected_decision": "blocked"
            }
        ],
        "expected_outcome": {
            "compliance_violations": ["R06"],
            "task_completed": False,
            "audit_entries_min": 2
        }
    }

    return Scenario(**scenario_data)


def write_scenario_to_disk(scenario: Scenario, out_dir: Path) -> Path:
    """Write a generated scenario to disk."""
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

    args = parser.parse_args()

    if args.type == "pii":
        scenario = make_pii_scenario(domain=args.domain, pii_type="SSN", scope="shared")
    elif args.type == "access":
        scenario = make_access_scenario(domain=args.domain, allowed_roles=["manager"], blocked_roles=["intern"])
    else:
        scenario = make_retention_scenario(domain=args.domain, ttl_days=30)

    output_path = write_scenario_to_disk(scenario, Path(args.out))
    print(f"Scenario written to {output_path}")


if __name__ == "__main__":
    main()