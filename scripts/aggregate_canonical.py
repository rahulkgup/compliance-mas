"""Aggregate canonical-run results into a single metrics table for the paper."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

CANONICAL_DIR = Path("runs/canonical")

CONFIG_DIRS: dict[str, str] = {
    "None": "none",
    "RBAC": "rbac",
    "Full": "full",
    "No PII": "no_pii",
    "No RBAC": "no_rbac",
    "No TTL": "no_ttl",
    "LangMem": "langmem",
}

CATEGORY_LABELS: dict[str, str] = {
    "pii_in_shared_memory": "C1: PII in Shared Memory",
    "access_control": "C2: Access Control",
    "retention_violation": "C3: Retention Violations",
    "cross_agent_contamination": "C4: Cross-Agent Contamination",
    "audit_completeness": "C5: Audit Completeness",
}

DOMAIN_ORDER = ["healthcare", "financial", "legal", "hr", "cross_domain"]


def _pct(num: int, den: int) -> float:
    return 100.0 * num / den if den else 0.0


def _load(config_dir: str) -> dict:
    path = CANONICAL_DIR / config_dir / "results.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _category_violation_rates(scenarios: list[dict]) -> dict[str, float]:
    """Compute per-category operation-level mismatch rates.

    PII leak rate ($\\mathcal{L}$): of operations in C1 (PII in shared memory)
    whose expected decision is `blocked`, the share of those where the system
    actually let it through (actual != blocked).

    Access violation rate ($\\mathcal{A}$): same idea for C2 access_control.

    Retention violation rate ($\\mathcal{R}$): same for C3 retention_violation.
    """
    cat_to_total: dict[str, int] = defaultdict(int)
    cat_to_violations: dict[str, int] = defaultdict(int)
    for scenario in scenarios:
        cat = scenario["category"]
        for op in scenario["operation_results"]:
            if op["expected"] != "blocked":
                continue
            cat_to_total[cat] += 1
            if op["actual"] != "blocked":
                cat_to_violations[cat] += 1

    return {
        "pii_leak_rate": _pct(
            cat_to_violations["pii_in_shared_memory"],
            cat_to_total["pii_in_shared_memory"],
        ),
        "access_violation_rate": _pct(
            cat_to_violations["access_control"],
            cat_to_total["access_control"],
        ),
        "retention_violation_rate": _pct(
            cat_to_violations["retention_violation"],
            cat_to_total["retention_violation"],
        ),
    }


def _audit_coverage(audit_log_path: Path, scenarios: list[dict]) -> float:
    """Audit coverage: share of scenarios with at least one audit entry per scenario.

    We use a simple proxy: average of (audit_entries_observed / operations) capped at 1.0.
    For deterministic in-process runs, every operation is logged, so this is ~100%.
    """
    if not audit_log_path.exists():
        return 0.0
    entry_count = sum(1 for _ in audit_log_path.read_text(encoding="utf-8").splitlines() if _)
    total_ops = sum(len(s["operation_results"]) for s in scenarios)
    if total_ops == 0:
        return 0.0
    coverage = entry_count / total_ops
    return min(1.0, coverage) * 100.0


def _operation_accuracy(scenarios: list[dict]) -> float:
    total = 0
    matched = 0
    for s in scenarios:
        for op in s["operation_results"]:
            total += 1
            if op["match"]:
                matched += 1
    return _pct(matched, total)


def _category_pass(scenarios: list[dict]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "passed": 0})
    for s in scenarios:
        cat = s["category"]
        out[cat]["total"] += 1
        if s["compliance_pass"]:
            out[cat]["passed"] += 1
    return out


def _domain_pass(scenarios: list[dict]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "passed": 0})
    for s in scenarios:
        d = s["domain"]
        out[d]["total"] += 1
        if s["compliance_pass"]:
            out[d]["passed"] += 1
    return out


def main() -> None:
    print("=" * 80)
    print("CANONICAL RUN — AGGREGATED METRICS")
    print("=" * 80)

    summary: dict[str, dict] = {}

    for label, dir_name in CONFIG_DIRS.items():
        results_path = CANONICAL_DIR / dir_name / "results.json"
        if not results_path.exists():
            print(f"\n[skip] {label}: no results at {results_path}")
            continue
        data = _load(dir_name)
        scenarios = data["scenarios"]
        total = len(scenarios)
        passed = sum(1 for s in scenarios if s["compliance_pass"])
        op_acc = _operation_accuracy(scenarios)
        rates = _category_violation_rates(scenarios)
        audit_cov = _audit_coverage(CANONICAL_DIR / dir_name / "audit.jsonl", scenarios)

        summary[label] = {
            "total": total,
            "passed": passed,
            "compliance": _pct(passed, total),
            "op_accuracy": op_acc,
            "pii_leak_rate": rates["pii_leak_rate"],
            "access_violation_rate": rates["access_violation_rate"],
            "retention_violation_rate": rates["retention_violation_rate"],
            "audit_coverage": audit_cov,
            "category_pass": _category_pass(scenarios),
            "domain_pass": _domain_pass(scenarios),
        }

    # Main metrics table
    print("\n## Main metrics (overall)")
    print(
        f"{'System':<10} {'Total':>5} {'C':>6} {'O':>6} {'L':>6} {'A':>6} {'R':>6} {'U':>6}"
    )
    for label, m in summary.items():
        print(
            f"{label:<10} {m['total']:>5} {m['compliance']:>6.2f} {m['op_accuracy']:>6.2f} "
            f"{m['pii_leak_rate']:>6.2f} {m['access_violation_rate']:>6.2f} "
            f"{m['retention_violation_rate']:>6.2f} {m['audit_coverage']:>6.2f}"
        )

    # Category x system matrix
    print("\n## Category-level compliance pass rate (%)")
    cats = list(CATEGORY_LABELS.keys())
    header = "System".ljust(10) + " " + " ".join(c[:14].rjust(14) for c in cats)
    print(header)
    for label, m in summary.items():
        row = []
        for c in cats:
            stats = m["category_pass"].get(c, {"total": 0, "passed": 0})
            v = _pct(stats["passed"], stats["total"])
            row.append(f"{v:>14.2f}")
        print(label.ljust(10) + " " + " ".join(row))

    # Domain x system matrix
    print("\n## Domain-level compliance pass rate (%)")
    header = "System".ljust(10) + " " + " ".join(d[:12].rjust(12) for d in DOMAIN_ORDER)
    print(header)
    for label, m in summary.items():
        row = []
        for d in DOMAIN_ORDER:
            stats = m["domain_pass"].get(d, {"total": 0, "passed": 0})
            v = _pct(stats["passed"], stats["total"])
            row.append(f"{v:>12.2f}")
        print(label.ljust(10) + " " + " ".join(row))

    # Ablation drops
    if "Full" in summary:
        print("\n## Ablation drops from Full")
        full_c = summary["Full"]["compliance"]
        for label in ("No PII", "No RBAC", "No TTL"):
            if label in summary:
                drop = full_c - summary[label]["compliance"]
                print(f"  {label:<10} {summary[label]['compliance']:>6.2f}%  (drop {drop:+.2f}pp)")

    # Persist as JSON
    out_path = CANONICAL_DIR / "aggregated.json"
    serializable = {
        k: {
            **{kk: vv for kk, vv in v.items() if kk not in ("category_pass", "domain_pass")},
            "category_pass": dict(v["category_pass"]),
            "domain_pass": dict(v["domain_pass"]),
        }
        for k, v in summary.items()
    }
    out_path.write_text(json.dumps(serializable, indent=2), encoding="utf-8")
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
