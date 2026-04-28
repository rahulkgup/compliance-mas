"""
Export 30 stratified scenarios to CSV for review.
Stratification: 6 failure_modes x 5 domains = 30 unique combinations,
picking the most representative scenario per cell.
"""

import csv
import json
from pathlib import Path

ALL_FAILURE_MODES = [
    "pii_leakage",
    "privilege_escalation",
    "zombie_data",
    "cross_agent_contamination",
    "audit_tampering",
    "incomplete_erasure",
]
ALL_DOMAINS = ["healthcare", "financial", "legal", "hr", "cross_domain"]

FIELDNAMES = [
    "scenario_id",
    "name",
    "domain",
    "category",
    "failure_mode",
    "regulations",
    "num_agents",
    "num_operations",
    "expected_decisions",
    "compliance_violations",
    "adversarial",
    "description",
]

files = sorted(Path("bench/scenarios").rglob("*.json"))

# Build lookup: (domain, failure_mode) -> list of scenarios
lookup: dict[tuple[str, str], list[dict]] = {}
for f in files:
    d = json.loads(f.read_text("utf-8"))
    key = (d.get("domain", ""), d.get("failure_mode", ""))
    lookup.setdefault(key, []).append(d)


# Pick best scenario per cell: prefer adversarial, else most operations
def pick(scenarios: list[dict]) -> dict:
    adversarial = [s for s in scenarios if "adversarial" in s.get("name", "").lower()]
    pool = adversarial if adversarial else scenarios
    return max(pool, key=lambda s: len(s.get("operations", [])))


rows = []
for fm in ALL_FAILURE_MODES:
    for domain in ALL_DOMAINS:
        candidates = lookup.get((domain, fm), [])
        if not candidates:
            # fallback: any scenario with this failure_mode
            candidates = [s for s in lookup.get((domain, ""), []) if s.get("failure_mode") == fm]
        if not candidates:
            print(f"WARNING: no scenario for {domain} x {fm}")
            continue

        s = pick(candidates)
        ops = s.get("operations", [])
        decisions = ", ".join(op.get("expected_decision", "") for op in ops)
        violations = ", ".join(s.get("expected_outcome", {}).get("compliance_violations", []))
        is_adversarial = "Yes" if "adversarial" in s.get("name", "").lower() else "No"

        rows.append(
            {
                "scenario_id": s.get("scenario_id"),
                "name": s.get("name"),
                "domain": s.get("domain"),
                "category": s.get("category"),
                "failure_mode": s.get("failure_mode"),
                "regulations": ", ".join(s.get("regulations", [])),
                "num_agents": len(s.get("agents", [])),
                "num_operations": len(ops),
                "expected_decisions": decisions,
                "compliance_violations": violations,
                "adversarial": is_adversarial,
                "description": s.get("description", ""),
            }
        )

out_path = Path("docs/stratified_review_30.csv")
out_path.parent.mkdir(parents=True, exist_ok=True)
with out_path.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
    writer.writeheader()
    writer.writerows(rows)

print(f"Exported {len(rows)} scenarios to {out_path}")
print("\nBreakdown:")
for fm in ALL_FAILURE_MODES:
    count = sum(1 for r in rows if r["failure_mode"] == fm)
    print(f"  {fm}: {count} scenarios")
