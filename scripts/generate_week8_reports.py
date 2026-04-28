#!/usr/bin/env python3
"""Generate Week 8 experiment tables, figures, and comparison artifacts."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

BAR_COLORS = [
    "#234d20",
    "#3f7d20",
    "#77b254",
    "#f3c623",
    "#ef5b0c",
    "#b9314f",
]
SYSTEM_COLORS = {
    "full": "#234d20",
    "rbac": "#3f7d20",
    "none": "#b9314f",
    "letta": "#ef5b0c",
    "langmem": "#3a86ff",
}


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _read_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def _safe_float(value: str) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _fmt_pct(value: float) -> str:
    return f"{value:.2f}\\%"


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _latex_escape(value: str) -> str:
    return value.replace("_", "\\_")


def _make_bar_chart_svg(
    title: str,
    rows: list[tuple[str, float]],
    *,
    out_path: Path,
    colors: dict[str, str] | None = None,
) -> None:
    width = 960
    height = 520
    left = 90
    right = 30
    top = 70
    bottom = 100
    chart_width = width - left - right
    chart_height = height - top - bottom
    max_value = max((value for _, value in rows), default=100.0)
    max_value = max(100.0, max_value)
    bar_gap = 20
    bar_width = max(30, int((chart_width - bar_gap * (len(rows) - 1)) / max(len(rows), 1)))

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#fffdf5"/>',
        f'<text x="{width / 2:.0f}" y="38" text-anchor="middle" '
        'font-family="Helvetica, Arial, sans-serif" font-size="24" fill="#1f2937">'
        f"{title}</text>",
        f'<line x1="{left}" y1="{top + chart_height}" x2="{left + chart_width}" '
        f'y2="{top + chart_height}" stroke="#374151" stroke-width="2"/>',
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top + chart_height}" '
        'stroke="#374151" stroke-width="2"/>',
    ]

    for tick in range(0, 101, 20):
        y = top + chart_height - (tick / max_value) * chart_height
        parts.append(
            f'<line x1="{left}" y1="{y:.1f}" x2="{left + chart_width}" y2="{y:.1f}" '
            'stroke="#e5e7eb" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{left - 12}" y="{y + 5:.1f}" text-anchor="end" '
            'font-family="Helvetica, Arial, sans-serif" font-size="12" fill="#4b5563">'
            f"{tick}</text>"
        )

    for index, (label, value) in enumerate(rows):
        x = left + index * (bar_width + bar_gap)
        bar_height = (value / max_value) * chart_height
        y = top + chart_height - bar_height
        fill = (
            colors.get(label, BAR_COLORS[index % len(BAR_COLORS)])
            if colors
            else BAR_COLORS[index % len(BAR_COLORS)]
        )
        parts.append(
            f'<rect x="{x}" y="{y:.1f}" width="{bar_width}" height="{bar_height:.1f}" '
            f'rx="6" fill="{fill}"/>'
        )
        parts.append(
            f'<text x="{x + bar_width / 2:.1f}" y="{y - 10:.1f}" text-anchor="middle" '
            'font-family="Helvetica, Arial, sans-serif" font-size="12" fill="#111827">'
            f"{value:.2f}%</text>"
        )
        parts.append(
            f'<text x="{x + bar_width / 2:.1f}" y="{top + chart_height + 28}" text-anchor="middle" '
            'font-family="Helvetica, Arial, sans-serif" font-size="12" fill="#374151">'
            f"{label}</text>"
        )

    parts.append("</svg>")
    _write_text(out_path, "\n".join(parts) + "\n")


def _build_internal_tables(metrics_rows: list[dict[str, str]], out_dir: Path) -> None:
    sorted_rows = sorted(metrics_rows, key=lambda row: row["baseline"])
    scenario_count = sorted_rows[0]["total_scenarios"] if sorted_rows else "0"
    lines = [
        "\\begin{tabular}{lrrrrr}",
        "\\hline",
        "Baseline & Compliance & OpAcc & PIILeak & AccessViol & RetentionViol \\\\",
        "\\hline",
    ]
    for row in sorted_rows:
        lines.append(
            f"{_latex_escape(row['baseline'])} & "
            f"{_fmt_pct(_safe_float(row['compliance_score_pct']))} & "
            f"{_fmt_pct(_safe_float(row['operation_accuracy_pct']))} & "
            f"{_fmt_pct(_safe_float(row['pii_leak_rate_pct']))} & "
            f"{_fmt_pct(_safe_float(row['access_violation_rate_pct']))} & "
            f"{_fmt_pct(_safe_float(row['retention_violation_rate_pct']))} \\\\"
        )
    lines.extend(["\\hline", "\\end{tabular}"])
    _write_text(out_dir / "internal_metrics_table.tex", "\n".join(lines) + "\n")

    chart_rows = [
        (row["baseline"], _safe_float(row["compliance_score_pct"])) for row in sorted_rows
    ]
    _make_bar_chart_svg(
        f"Internal Baseline Compliance ({scenario_count} Scenarios)",
        chart_rows,
        out_path=out_dir / "internal_compliance_scores.svg",
        colors=SYSTEM_COLORS,
    )


def _build_external_tables(system_rows: list[dict[str, str]], out_dir: Path) -> None:
    scenario_count = system_rows[0]["total_scenarios"] if system_rows else "0"
    lines = [
        "\\begin{tabular}{lrrr}",
        "\\hline",
        "System & Total & Passed & Compliance \\\\",
        "\\hline",
    ]
    chart_rows: list[tuple[str, float]] = []
    for row in system_rows:
        total = int(row["total_scenarios"])
        passed = int(row["passed"])
        compliance = (passed / total * 100.0) if total else 0.0
        chart_rows.append((row["system"], compliance))
        lines.append(
            f"{_latex_escape(row['system'])} & {total} & {passed} & {_fmt_pct(compliance)} \\\\"
        )
    lines.extend(["\\hline", "\\end{tabular}"])
    _write_text(out_dir / "external_systems_table.tex", "\n".join(lines) + "\n")
    _make_bar_chart_svg(
        f"External System Comparison ({scenario_count} Scenarios)",
        chart_rows,
        out_path=out_dir / "external_system_comparison.svg",
        colors=SYSTEM_COLORS,
    )


def _build_rbac_impact_report(
    previous_metrics: list[dict[str, str]],
    current_metrics: list[dict[str, str]],
    out_dir: Path,
) -> None:
    previous_map = {row["baseline"]: row for row in previous_metrics}
    current_map = {row["baseline"]: row for row in current_metrics}
    tracked = ["rbac", "full"]

    csv_path = out_dir / "rbac_impact.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "baseline",
                "previous_total",
                "previous_passed",
                "previous_compliance_pct",
                "current_total",
                "current_passed",
                "current_compliance_pct",
                "delta_pct_points",
            ],
        )
        writer.writeheader()
        for baseline in tracked:
            prev = previous_map[baseline]
            curr = current_map[baseline]
            delta = _safe_float(curr["compliance_score_pct"]) - _safe_float(
                prev["compliance_score_pct"]
            )
            writer.writerow(
                {
                    "baseline": baseline,
                    "previous_total": prev["total_scenarios"],
                    "previous_passed": prev["passed_scenarios"],
                    "previous_compliance_pct": prev["compliance_score_pct"],
                    "current_total": curr["total_scenarios"],
                    "current_passed": curr["passed_scenarios"],
                    "current_compliance_pct": curr["compliance_score_pct"],
                    "delta_pct_points": f"{delta:.2f}",
                }
            )

    markdown_lines = [
        "# RBAC Impact Summary",
        "",
        "| Baseline | Prev Pass/Total | Prev Compliance | Current Pass/Total | Current Compliance | Delta |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for baseline in tracked:
        prev = previous_map[baseline]
        curr = current_map[baseline]
        delta = _safe_float(curr["compliance_score_pct"]) - _safe_float(
            prev["compliance_score_pct"]
        )
        markdown_lines.append(
            f"| {baseline} | {prev['passed_scenarios']}/{prev['total_scenarios']} | "
            f"{prev['compliance_score_pct']}% | {curr['passed_scenarios']}/{curr['total_scenarios']} | "
            f"{curr['compliance_score_pct']}% | {delta:.2f} pts |"
        )
    _write_text(out_dir / "rbac_impact.md", "\n".join(markdown_lines) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Week 8 report artifacts.")
    parser.add_argument(
        "--internal-metrics",
        type=Path,
        default=Path("runs/w8_206_metrics/metrics_summary.csv"),
        help="CSV from summarize_experiment_runs.py for the current benchmark.",
    )
    parser.add_argument(
        "--previous-internal-metrics",
        type=Path,
        default=Path("runs/w8_internal_metrics/metrics_summary.csv"),
        help="Older internal metrics CSV used for RBAC/full comparison.",
    )
    parser.add_argument(
        "--external-summary",
        type=Path,
        default=Path("runs/w8_comparative_all_206/system_summary.csv"),
        help="External system comparison summary CSV.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("runs/w8_week8_reports"),
        help="Directory for generated tables, charts, and comparison reports.",
    )
    args = parser.parse_args()

    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    internal_rows = _read_csv(args.internal_metrics)
    previous_internal_rows = _read_csv(args.previous_internal_metrics)
    external_rows = _read_csv(args.external_summary)

    _build_internal_tables(internal_rows, out_dir)
    _build_external_tables(external_rows, out_dir)
    _build_rbac_impact_report(previous_internal_rows, internal_rows, out_dir)

    manifest = {
        "internal_metrics": str(args.internal_metrics),
        "previous_internal_metrics": str(args.previous_internal_metrics),
        "external_summary": str(args.external_summary),
        "artifacts": [
            "internal_metrics_table.tex",
            "internal_compliance_scores.svg",
            "external_systems_table.tex",
            "external_system_comparison.svg",
            "rbac_impact.csv",
            "rbac_impact.md",
        ],
    }
    _write_text(out_dir / "manifest.json", json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
