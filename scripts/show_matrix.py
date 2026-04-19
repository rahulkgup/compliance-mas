import json
from collections import defaultdict
from pathlib import Path

ALL_FAILURE_MODES = [
    "pii_leakage",
    "pii_passthrough_via_share",
    "privilege_escalation",
    "role_boundary_violation",
    "zombie_data",
    "orphaned_retention",
    "cross_agent_contamination",
    "memory_poisoning",
    "audit_gap",
    "audit_tampering",
    "silent_policy_bypass",
    "incomplete_erasure",
]
ALL_DOMAINS = ["healthcare", "financial", "legal", "hr", "cross_domain"]

files = sorted(Path("bench/scenarios").rglob("*.json"))
matrix = defaultdict(set)
counts = defaultdict(lambda: defaultdict(int))

for f in files:
    d = json.loads(f.read_text("utf-8"))
    domain = d.get("domain", "unknown")
    fm = d.get("failure_mode") or "null"
    matrix[domain].add(fm)
    counts[domain][fm] += 1

print(f"Total scenarios: {len(files)}\n")
print(f"{'':30}", end="")
for d in ALL_DOMAINS:
    print(f"{d[:12]:14}", end="")
print()
print("-" * 100)

gaps = []
for fm in ALL_FAILURE_MODES:
    print(f"{fm:30}", end="")
    for d in ALL_DOMAINS:
        n = counts[d].get(fm, 0)
        print(f"{str(n) if n else '---':14}", end="")
        if n == 0:
            gaps.append((d, fm))
    print()

print(f"\nGaps to fill: {len(gaps)}")
for d, fm in gaps:
    print(f"  {d} x {fm}")
