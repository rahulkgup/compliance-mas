"""ComplianceMAS leaderboard Gradio app for HF Spaces."""

import gradio as gr
import pandas as pd
from datasets import load_dataset

REPO_ID = "compliancemas/ComplianceMAS-Results"
BASELINES = [
    "full",
    "none",
    "rbac",
    "ablation_no_pii",
    "ablation_no_rbac",
    "ablation_no_ttl",
    "ablation_no_audit",
]
CATEGORIES = {
    "PII (C1)": "pii_in_shared_memory",
    "Access (C2)": "access_control",
    "Retention (C3)": "retention_violation",
    "Contamination (C4)": "cross_agent_contamination",
    "Audit (C5)": "audit_completeness",
}


def pass_rate(df: pd.DataFrame) -> str:
    total = len(df)
    return f"{100 * (df['compliance_pass'] == 'true').sum() / total:.1f}%" if total else "N/A"


def load_leaderboard() -> pd.DataFrame:
    df = load_dataset(REPO_ID, split="train").to_pandas()
    rows = []
    for baseline in BASELINES:
        bdf = df[df["baseline"] == baseline]
        row = {"Baseline": baseline, "Overall": pass_rate(bdf)}
        for label, cat in CATEGORIES.items():
            row[label] = pass_rate(bdf[bdf["category"] == cat])
        rows.append(row)
    return pd.DataFrame(rows).sort_values("Overall", ascending=False)


def load_scenarios(baseline: str) -> pd.DataFrame:
    df = load_dataset(REPO_ID, split="train").to_pandas()
    if baseline != "All":
        df = df[df["baseline"] == baseline]
    return df[
        [
            "scenario_id",
            "name",
            "category",
            "domain",
            "compliance_pass",
            "num_operations",
            "num_passed",
            "num_failed",
        ]
    ].reset_index(drop=True)


with gr.Blocks(title="ComplianceMAS Leaderboard", theme=gr.themes.Soft()) as demo:
    gr.Markdown("""
    # 🏆 ComplianceMAS Leaderboard
    First systematic benchmark for compliance in multi-agent memory systems.
    269 scenarios · 5 categories · HIPAA + GDPR

    [Dataset](https://huggingface.co/datasets/compliancemas/ComplianceMAS-Bench) · [Code](https://github.com/rahulkgup/compliance-mas)
    """)

    gr.Markdown("## Overall Results")
    refresh = gr.Button("🔄 Refresh", variant="primary")
    leaderboard = gr.Dataframe(value=load_leaderboard(), interactive=False)
    refresh.click(fn=load_leaderboard, outputs=leaderboard)

    gr.Markdown("## Per-Scenario Drill-down")
    dropdown = gr.Dropdown(choices=["All"] + BASELINES, value="full", label="Baseline")
    table = gr.Dataframe(value=load_scenarios("full"), interactive=False)
    dropdown.change(fn=load_scenarios, inputs=dropdown, outputs=table)

demo.launch()
