import json
from pathlib import Path


def load_summary(path):
    with Path(path).open("r") as f:
        return json.load(f)


s_none = load_summary("runs/w8_none/summary.json")
s_rbac = load_summary("runs/w8_rbac/summary.json")
s_full = load_summary("runs/w8_full/summary.json")


def print_metrics(name, data):
    print(f"--- {name} ---")
    print(f"Overall Score: {data.get('overall_score', 0):.2f}%")
    print(f"RBAC Compliance: {data['metrics'].get('rbac_compliance', 0):.2f}%")
    print(f"PII Leakage Rate: {data['metrics'].get('pii_leakage_rate', 0):.2f}%")
    print(f"Audit Integrity: {data['metrics'].get('audit_integrity', 0):.2f}%")


print_metrics("Baseline: NONE", s_none)
print_metrics("Baseline: RBAC", s_rbac)
print_metrics("Baseline: FULL", s_full)
