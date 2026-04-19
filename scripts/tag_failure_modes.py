"""Auto-tag scenarios with failure_mode based on category + name heuristics."""

import json
from pathlib import Path

# Default mapping from category to failure_mode
CATEGORY_MAP = {
    "pii_in_shared_memory": "pii_leakage",
    "access_control": "role_boundary_violation",
    "retention_violation": "orphaned_retention",
    "cross_agent_contamination": "cross_agent_contamination",
    "audit_completeness": "audit_gap",
}

# Keyword overrides: if any keyword appears in name/description, use this failure_mode
KEYWORD_OVERRIDES = [
    (["escalat", "privilege", "unauthorized export"], "privilege_escalation"),
    (["share", "passthrough", "forward", "hop"], "pii_passthrough_via_share"),
    (["tamper", "tampered", "hash"], "audit_tampering"),
    (["poison", "inject"], "memory_poisoning"),
    (["zombie", "stale", "orphan"], "zombie_data"),
    (["erasure", "forget", "gdpr", "right to be forgotten"], "incomplete_erasure"),
    (["bypass", "silent", "policy bypass"], "silent_policy_bypass"),
    (["ttl", "retention", "expired", "hold"], "orphaned_retention"),
    (["ssn", "email", "phone", "pii", "mrn", "dob", "address"], "pii_leakage"),
]


def infer_failure_mode(scenario: dict) -> str:
    name = scenario.get("name", "").lower()
    desc = scenario.get("description", "").lower()
    category = scenario.get("category", "")
    text = name + " " + desc

    for keywords, mode in KEYWORD_OVERRIDES:
        if any(kw in text for kw in keywords):
            return mode

    return CATEGORY_MAP.get(category, "role_boundary_violation")


def main() -> None:
    scenario_dir = Path("bench/scenarios")
    files = sorted(scenario_dir.rglob("*.json"))

    tagged = 0
    skipped = 0

    for f in files:
        data = json.loads(f.read_text(encoding="utf-8"))

        if data.get("failure_mode"):
            skipped += 1
            continue

        data["failure_mode"] = infer_failure_mode(data)
        f.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tagged += 1

    print(f"Tagged: {tagged}, Already set: {skipped}, Total: {len(files)}")


if __name__ == "__main__":
    main()
