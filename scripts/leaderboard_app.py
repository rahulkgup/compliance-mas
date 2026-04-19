import gradio as gr
import pandas as pd
from datasets import load_dataset


def load_results():
    ds = load_dataset("compliancemas/ComplianceMAS-Results", split="train")
    df = ds.to_pandas()

    summary = []
    for baseline in df["baseline"].unique():
        bdf = df[df["baseline"] == baseline]
        total = len(bdf)
        passed = (bdf["compliance_pass"] == "true").sum()
        rate = 100 * passed / total if total > 0 else 0

        by_category = {}
        for cat in bdf["category"].unique():
            cdf = bdf[bdf["category"] == cat]
            cp = (cdf["compliance_pass"] == "true").sum()
            by_category[cat] = f"{100 * cp / len(cdf):.1f}%"

        summary.append(
            {
                "Baseline": baseline,
                "Overall": f"{rate:.1f}%",
                "PII (C1)": by_category.get("pii_in_shared_memory", "N/A"),
                "Access (C2)": by_category.get("access_control", "N/A"),
                "Retention (C3)": by_category.get("retention_violation", "N/A"),
                "Contamination (C4)": by_category.get("cross_agent_contamination", "N/A"),
                "Audit (C5)": by_category.get("audit_completeness", "N/A"),
            }
        )

    return pd.DataFrame(summary).sort_values("Overall", ascending=False)


def load_scenario_results(baseline):
    ds = load_dataset("compliancemas/ComplianceMAS-Results", split="train")
    df = ds.to_pandas()
    if baseline != "All":
        df = df[df["baseline"] == baseline]
    df = df.reset_index(drop=True)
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
    ]


BASELINES = [
    "All",
    "full",
    "none",
    "rbac",
    "ablation_no_pii",
    "ablation_no_rbac",
    "ablation_no_ttl",
    "ablation_no_audit",
]

with gr.Blocks(title="ComplianceMAS Leaderboard", theme=gr.themes.Soft()) as demo:
    gr.Markdown("""
    # 🏆 ComplianceMAS Leaderboard
    **The first systematic benchmark for compliance in multi-agent memory systems.**

    Evaluating compliance behaviour across HIPAA and GDPR requirements in 269 scenarios
    spanning 5 failure-mode categories and 4 regulated domains.

    📄 [Paper](#) | 🤗 [Dataset](https://huggingface.co/datasets/compliancemas/ComplianceMAS-Bench) |
    💻 [Code](https://github.com/rahulkgup/compliance-mas)
    """)

    gr.Markdown("## 📊 Overall Results")
    with gr.Row():
        refresh_btn = gr.Button("🔄 Refresh Results", variant="primary")

    leaderboard_table = gr.Dataframe(
        value=load_results(),
        label="Compliance Pass Rate by Baseline and Category",
        interactive=False,
    )

    refresh_btn.click(fn=load_results, outputs=leaderboard_table)

    gr.Markdown("## 🔍 Per-Scenario Results")
    baseline_dropdown = gr.Dropdown(choices=BASELINES, value="full", label="Select Baseline")
    scenario_table = gr.Dataframe(
        value=load_scenario_results("full"),
        label="Scenario Results",
        interactive=False,
    )

    baseline_dropdown.change(
        fn=load_scenario_results, inputs=baseline_dropdown, outputs=scenario_table
    )

    gr.Markdown("""
    ## ℹ️ About

    | Baseline | Description |
    |----------|-------------|
    | `full` | Complete middleware: PII Scanner → RBAC → TTL → Audit |
    | `none` | No compliance middleware |
    | `rbac` | RBAC only |
    | `ablation_no_pii` | Full minus PII scanner |
    | `ablation_no_rbac` | Full minus RBAC enforcer |
    | `ablation_no_ttl` | Full minus TTL enforcer |
    | `ablation_no_audit` | Full minus audit logger |

    **Regulations covered:** HIPAA §164.502, §164.312 · GDPR Art. 5, 17, 25
    """)

demo.launch()
