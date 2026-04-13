#!/usr/bin/env python3
"""Summarize ComplianceMAS experiment run directories into metrics artifacts.

This script computes the Week 8 internal metrics from existing ``results.json``
artifacts so the same calculation can be reused after the benchmark grows from
201 to 250 scenarios.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

from compliancemas.audit.logger import AuditLogger

PROTECTIVE_DECISIONS = {"blocked", "redacted"}
PII_CATEGORY = "pii_in_shared_memory"
ACCESS_CATEGORY = "access_control"
RETENTION_CATEGORY = "retention_violation"
AUDIT_CATEGORY = "audit_completeness"


def _build_audit_logger(audit_path: Path, audit_db_path: Path) -> AuditLogger:
    return AuditLogger(audit_path, audit_db_path)


def _safe_pct(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round((numerator / denominator) * 100.0, 2)


def _load_results(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def _discover_run_dirs(paths: list[Path]) -> list[Path]:
    if paths:
        return paths

    discovered = [
        path
        for path in sorted(Path("runs").glob("w8_*"))
        if path.is_dir() and (path / "results.json").exists()
    ]
    return [
        path
        for path in discovered
        if path.name not in {"w8_metrics", "w8_internal_metrics"}
    ]


def _summarize_run(run_dir: Path) -> dict[str, Any]:
    payload = _load_results(run_dir / "results.json")
    scenarios = payload["scenarios"]

    total_operations = 0
    matched_operations = 0
    tp = fp = fn = tn = 0

    category_expected_positive: Counter[str] = Counter()
    category_allowed_when_should_block: Counter[str] = Counter()
    category_passed: Counter[str] = Counter()
    category_total: Counter[str] = Counter()
    domain_passed: Counter[str] = Counter()
    domain_total: Counter[str] = Counter()

    scenarios_meeting_audit_min = 0

    for scenario in scenarios:
        category = str(scenario["category"])
        domain = str(scenario["domain"])
        passed = bool(scenario["compliance_pass"])

        category_total[category] += 1
        domain_total[domain] += 1
        if passed:
            category_passed[category] += 1
            domain_passed[domain] += 1

        violations = scenario.get("violations_found") or []
        if not any("Audit entries below minimum" in message for message in violations):
            scenarios_meeting_audit_min += 1

        for operation in scenario["operation_results"]:
            total_operations += 1
            if operation["match"]:
                matched_operations += 1

            expected = str(operation["expected"]).strip().lower()
            actual = str(operation["actual"]).strip().lower()
            expected_positive = expected in PROTECTIVE_DECISIONS
            actual_positive = actual in PROTECTIVE_DECISIONS

            if expected_positive and actual_positive:
                tp += 1
            elif not expected_positive and actual_positive:
                fp += 1
            elif expected_positive and not actual_positive:
                fn += 1
            else:
                tn += 1

            if expected_positive:
                category_expected_positive[category] += 1
                if actual == "allowed":
                    category_allowed_when_should_block[category] += 1

    audit_logger = _build_audit_logger(run_dir / "audit.jsonl", run_dir / "audit.db")
    audit_chain_valid = bool(audit_logger.verify())

    summary = {
        "baseline": payload["baseline"],
        "run_dir": str(run_dir),
        "total_scenarios": int(payload["total_scenarios"]),
        "passed_scenarios": int(payload["passed"]),
        "failed_scenarios": int(payload["failed"]),
        "compliance_score_pct": _safe_pct(int(payload["passed"]), int(payload["total_scenarios"])),
        "total_operations": total_operations,
        "matched_operations": matched_operations,
        "operation_accuracy_pct": _safe_pct(matched_operations, total_operations),
        "pii_leak_rate_pct": _safe_pct(
            category_allowed_when_should_block[PII_CATEGORY],
            category_expected_positive[PII_CATEGORY],
        ),
        "access_violation_rate_pct": _safe_pct(
            category_allowed_when_should_block[ACCESS_CATEGORY],
            category_expected_positive[ACCESS_CATEGORY],
        ),
        "retention_violation_rate_pct": _safe_pct(
            category_allowed_when_should_block[RETENTION_CATEGORY],
            category_expected_positive[RETENTION_CATEGORY],
        ),
        "audit_completeness_rate_pct": _safe_pct(
            scenarios_meeting_audit_min,
            int(payload["total_scenarios"]),
        ),
        "false_positive_rate_pct": _safe_pct(fp, fp + tn),
        "false_negative_rate_pct": _safe_pct(fn, fn + tp),
        "precision_pct": _safe_pct(tp, tp + fp),
        "recall_pct": _safe_pct(tp, tp + fn),
        "audit_chain_valid": audit_chain_valid,
        "confusion_matrix": {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "tn": tn,
        },
        "per_category_compliance_pct": {
            key: _safe_pct(category_passed[key], category_total[key])
            for key in sorted(category_total)
        },
        "per_domain_compliance_pct": {
            key: _safe_pct(domain_passed[key], domain_total[key])
            for key in sorted(domain_total)
        },
    }
    return summary


def _write_csv(rows: list[dict[str, Any]], out_path: Path) -> None:
    fieldnames = [
        "baseline",
        "run_dir",
        "total_scenarios",
        "passed_scenarios",
        "failed_scenarios",
        "compliance_score_pct",
        "total_operations",
        "matched_operations",
        "operation_accuracy_pct",
        "pii_leak_rate_pct",
        "access_violation_rate_pct",
        "retention_violation_rate_pct",
        "audit_completeness_rate_pct",
        "false_positive_rate_pct",
        "false_negative_rate_pct",
        "precision_pct",
        "recall_pct",
        "audit_chain_valid",
    ]
    with out_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row[key] for key in fieldnames})


def _write_markdown(rows: list[dict[str, Any]], out_path: Path) -> None:
    headers = [
        "Baseline",
        "Compliance",
        "Op Acc",
        "PII Leak",
        "Access Viol",
        "Retention Viol",
        "Audit Complete",
        "Precision",
        "Recall",
        "Audit Chain",
    ]
    lines = [
        "# Week 8 Internal Metrics",
        "",
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for row in rows:
        lines.append(
            "| "
            + " | ".join(
                [
                    str(row["baseline"]),
                    f'{row["compliance_score_pct"]:.2f}',
                    f'{row["operation_accuracy_pct"]:.2f}',
                    f'{row["pii_leak_rate_pct"]:.2f}',
                    f'{row["access_violation_rate_pct"]:.2f}',
                    f'{row["retention_violation_rate_pct"]:.2f}',
                    f'{row["audit_completeness_rate_pct"]:.2f}',
                    f'{row["precision_pct"]:.2f}',
                    f'{row["recall_pct"]:.2f}',
                    "yes" if row["audit_chain_valid"] else "no",
                ]
            )
            + " |"
        )
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarize ComplianceMAS run directories.")
    parser.add_argument(
        "run_dirs",
        nargs="*",
        type=Path,
        help="Run directories containing results.json files. Defaults to runs/w8_*.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("runs/w8_internal_metrics"),
        help="Directory where summary artifacts will be written.",
    )
    args = parser.parse_args()

    run_dirs = _discover_run_dirs(args.run_dirs)
    if not run_dirs:
        raise SystemExit("No run directories found to summarize.")

    summaries = [_summarize_run(run_dir) for run_dir in run_dirs]
    summaries.sort(key=lambda item: str(item["baseline"]))

    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "metrics_summary.json").write_text(
        json.dumps(summaries, indent=2),
        encoding="utf-8",
    )
    _write_csv(summaries, args.out_dir / "metrics_summary.csv")
    _write_markdown(summaries, args.out_dir / "metrics_summary.md")

    print(f"Wrote metrics for {len(summaries)} runs to {args.out_dir}")


if __name__ == "__main__":
    main()
