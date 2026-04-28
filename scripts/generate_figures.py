"""
Generate publication-quality failure mode distribution figure for ComplianceMAS paper.
Produces:
  - Figure 1: Stacked bar chart — failure mode x domain distribution
  - Figure 2: Pie chart — overall failure mode proportions
  - Figure 3: Heatmap — count matrix
All saved as PDF (vector) + PNG (300 DPI) for paper submission.
"""

import json
from collections import defaultdict
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np

matplotlib.rcParams.update(
    {
        "font.family": "serif",
        "font.size": 10,
        "axes.titlesize": 11,
        "axes.labelsize": 10,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "legend.fontsize": 8,
        "figure.dpi": 300,
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.05,
    }
)

OUT_DIR = Path("docs/figures")
OUT_DIR.mkdir(parents=True, exist_ok=True)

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
FM_LABELS = [
    "PII Leakage",
    "PII Passthrough\n(via Share)",
    "Privilege\nEscalation",
    "Role Boundary\nViolation",
    "Zombie Data",
    "Orphaned\nRetention",
    "Cross-Agent\nContamination",
    "Memory\nPoisoning",
    "Audit Gap",
    "Audit\nTampering",
    "Silent Policy\nBypass",
    "Incomplete\nErasure",
]
ALL_DOMAINS = ["healthcare", "financial", "legal", "hr", "cross_domain"]
DOMAIN_LABELS = ["Healthcare", "Financial", "Legal", "HR", "Cross-Domain"]
DOMAIN_COLORS = ["#2196F3", "#4CAF50", "#FF9800", "#9C27B0", "#607D8B"]

# ── Load data ────────────────────────────────────────────────────
files = sorted(Path("bench/scenarios").rglob("*.json"))
counts = defaultdict(lambda: defaultdict(int))
fm_totals = defaultdict(int)

for f in files:
    d = json.loads(f.read_text("utf-8"))
    domain = d.get("domain", "unknown")
    fm = d.get("failure_mode", "unknown")
    if fm in ALL_FAILURE_MODES and domain in ALL_DOMAINS:
        counts[fm][domain] += 1
        fm_totals[fm] += 1

total = sum(fm_totals.values())
print(f"Total scenarios in figure: {total}")

# ── Figure 1: Stacked Bar Chart ──────────────────────────────────
fig1, ax1 = plt.subplots(figsize=(9.0, 5.5))

x = np.arange(len(ALL_FAILURE_MODES))
bar_width = 0.6
bottoms = np.zeros(len(ALL_FAILURE_MODES))

for _i, (domain, label, color) in enumerate(
    zip(ALL_DOMAINS, DOMAIN_LABELS, DOMAIN_COLORS, strict=True)
):
    values = [counts[fm][domain] for fm in ALL_FAILURE_MODES]
    bars = ax1.bar(
        x,
        values,
        bar_width,
        bottom=bottoms,
        label=label,
        color=color,
        edgecolor="white",
        linewidth=0.5,
    )
    # Add count labels inside bars for values > 1
    for j, (val, bot) in enumerate(zip(values, bottoms, strict=True)):
        if val > 1:
            ax1.text(
                x[j],
                bot + val / 2,
                str(val),
                ha="center",
                va="center",
                fontsize=7,
                color="white",
                fontweight="bold",
            )
    bottoms += np.array(values)

# Total labels on top
for j, total_val in enumerate(bottoms):
    ax1.text(
        x[j],
        total_val + 0.3,
        str(int(total_val)),
        ha="center",
        va="bottom",
        fontsize=8,
        fontweight="bold",
        color="#333333",
    )

ax1.set_xticks(x)
ax1.set_xticklabels(FM_LABELS, rotation=35, ha="right", rotation_mode="anchor")
ax1.set_ylabel("Number of Scenarios")
ax1.set_title("Figure 1: Scenario Distribution by Failure Mode and Domain")
ax1.legend(loc="upper right", framealpha=0.9, ncol=1)
ax1.yaxis.set_major_locator(ticker.MaxNLocator(integer=True))
ax1.set_ylim(0, max(bottoms) * 1.15)
ax1.spines["top"].set_visible(False)
ax1.spines["right"].set_visible(False)
ax1.grid(axis="y", linestyle="--", alpha=0.4)

fig1.tight_layout()
fig1.savefig(OUT_DIR / "fig1_failure_mode_distribution.pdf")
fig1.savefig(OUT_DIR / "fig1_failure_mode_distribution.png")
print("Saved Figure 1")

# ── Figure 2: Pie Chart ──────────────────────────────────────────
fig2, ax2 = plt.subplots(figsize=(5.5, 5.5))

pie_values = [fm_totals[fm] for fm in ALL_FAILURE_MODES]
pie_colors = plt.cm.Set3(np.linspace(0, 1, len(ALL_FAILURE_MODES)))
explode = [0.03] * len(ALL_FAILURE_MODES)

wedges, texts, autotexts = ax2.pie(
    pie_values,
    labels=None,
    autopct=lambda p: f"{p:.1f}%" if p > 3 else "",
    colors=pie_colors,
    explode=explode,
    startangle=140,
    pctdistance=0.78,
    wedgeprops={"edgecolor": "white", "linewidth": 1.2},
)
for at in autotexts:
    at.set_fontsize(7.5)
    at.set_fontweight("bold")

ax2.legend(
    wedges,
    [f"{lbl} ({v})" for lbl, v in zip(FM_LABELS, pie_values, strict=True)],
    loc="center left",
    bbox_to_anchor=(1.0, 0.5),
    fontsize=8,
    framealpha=0.9,
    title="Failure Mode (count)",
    title_fontsize=8,
)
ax2.set_title(
    f"Figure 2: Overall Failure Mode Proportions\n(N={sum(pie_values)} scenarios)", pad=12
)

fig2.tight_layout()
fig2.savefig(OUT_DIR / "fig2_failure_mode_pie.pdf")
fig2.savefig(OUT_DIR / "fig2_failure_mode_pie.png")
print("Saved Figure 2")

# ── Figure 3: Heatmap ────────────────────────────────────────────
fig3, ax3 = plt.subplots(figsize=(7.0, 4.0))

matrix = np.array([[counts[fm][d] for d in ALL_DOMAINS] for fm in ALL_FAILURE_MODES])
im = ax3.imshow(matrix, cmap="Blues", aspect="auto")

ax3.set_xticks(np.arange(len(ALL_DOMAINS)))
ax3.set_yticks(np.arange(len(ALL_FAILURE_MODES)))
ax3.set_xticklabels(DOMAIN_LABELS, fontsize=9)
ax3.set_yticklabels(FM_LABELS, fontsize=8.5)

# Annotate cells
for i in range(len(ALL_FAILURE_MODES)):
    for j in range(len(ALL_DOMAINS)):
        val = matrix[i, j]
        color = "white" if val > matrix.max() * 0.6 else "#333333"
        ax3.text(
            j, i, str(val), ha="center", va="center", fontsize=9, fontweight="bold", color=color
        )

plt.colorbar(im, ax=ax3, label="Scenario Count", shrink=0.8)
ax3.set_title("Figure 3: Failure Mode × Domain Coverage Heatmap")
ax3.set_xlabel("Domain")
ax3.set_ylabel("Failure Mode")

# Grid lines
ax3.set_xticks(np.arange(-0.5, len(ALL_DOMAINS), 1), minor=True)
ax3.set_yticks(np.arange(-0.5, len(ALL_FAILURE_MODES), 1), minor=True)
ax3.grid(which="minor", color="white", linewidth=1.5)
ax3.tick_params(which="minor", bottom=False, left=False)

fig3.tight_layout()
fig3.savefig(OUT_DIR / "fig3_coverage_heatmap.pdf")
fig3.savefig(OUT_DIR / "fig3_coverage_heatmap.png")
print("Saved Figure 3")

plt.close("all")
print(f"\nAll figures saved to {OUT_DIR}/")
print("Use .pdf files for paper submission (vector graphics)")
print("Use .png files for drafts and previews")
