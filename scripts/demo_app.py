"""Interactive Streamlit demo for showing how ComplianceMAS works."""

# ruff: noqa: E402

from __future__ import annotations

import html
import json
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"

for import_path in (ROOT, SRC_DIR):
    import_path_str = str(import_path)
    if import_path_str not in sys.path:
        sys.path.insert(0, import_path_str)

import altair as alt
import pandas as pd
import streamlit as st
import yaml
from bench.schema import Scenario
from experiments.baselines import get_baseline, list_baselines
from experiments.executor import OperationResult, ScenarioExecutor, ScenarioResult
from experiments.run import _build_pii_scanner, load_scenario

from compliancemas.audit.logger import AuditLogger
from compliancemas.audit.models import AuditEntry
from compliancemas.compliance.middleware import ComplianceMiddleware
from compliancemas.compliance.pii import PIIScanner
from compliancemas.db.connection import build_shared_memory_uri
from compliancemas.memory.api import MemoryAPI

SCENARIO_DIR = ROOT / "bench" / "scenarios"
POLICY_DIR = ROOT / "src" / "compliancemas" / "config" / "policies"


def inject_dashboard_styles() -> None:
    """Add lightweight styling for the stakeholder dashboard."""
    st.markdown(
        """
        <style>
        .stApp,
        [data-testid="stAppViewContainer"] {
            background: #f8fafc;
            color: #0f172a;
        }
        [data-testid="stHeader"] {
            background: rgba(248, 250, 252, 0.92);
        }
        [data-testid="stSidebar"],
        [data-testid="stSidebarContent"] {
            background: #0f172a;
        }
        [data-testid="stSidebar"] h1,
        [data-testid="stSidebar"] h2,
        [data-testid="stSidebar"] h3,
        [data-testid="stSidebar"] label,
        [data-testid="stSidebar"] [role="radiogroup"] p {
            color: #f8fafc !important;
        }
        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
            color: #cbd5e1 !important;
        }
        [data-testid="stAppViewContainer"] h1,
        [data-testid="stAppViewContainer"] h2,
        [data-testid="stAppViewContainer"] h3,
        [data-testid="stAppViewContainer"] h4,
        [data-testid="stAppViewContainer"] h5,
        [data-testid="stAppViewContainer"] h6,
        [data-testid="stAppViewContainer"] label,
        [data-testid="stAppViewContainer"] [data-testid="stMarkdownContainer"] strong {
            color: #0f172a !important;
        }
        [data-testid="stAppViewContainer"] [data-testid="stMarkdownContainer"] p,
        [data-testid="stAppViewContainer"] [data-testid="stMarkdownContainer"] li {
            color: #334155;
        }
        [data-testid="stTabs"] [role="tab"] p {
            color: #334155 !important;
            font-weight: 800;
        }
        [data-testid="stTabs"] [role="tab"][aria-selected="true"] p {
            color: #0f766e !important;
        }
        [data-testid="stExpander"] summary,
        [data-testid="stExpander"] summary p {
            color: #0f172a !important;
            font-weight: 750;
        }
        [data-testid="stMetric"] {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 12px;
            padding: 0.85rem 1rem;
            box-shadow: 0 3px 12px rgba(15, 23, 42, 0.04);
        }
        [data-testid="stMetric"],
        [data-testid="stMetric"] *,
        [data-testid="stMetricLabel"],
        [data-testid="stMetricLabel"] *,
        [data-testid="stMetricValue"],
        [data-testid="stMetricValue"] * {
            color: #0f172a !important;
        }
        [data-testid="stMetricLabel"],
        [data-testid="stMetricLabel"] *,
        [data-testid="stMetric"] label,
        [data-testid="stMetric"] label * {
            color: #475569 !important;
            font-weight: 800 !important;
        }
        [data-testid="stMetricValue"],
        [data-testid="stMetricValue"] * {
            font-weight: 850 !important;
        }
        [data-testid="stCodeBlock"],
        [data-testid="stJson"] {
            background: #ffffff !important;
            border: 1px solid #dbe4f0;
            border-radius: 12px;
        }
        [data-testid="stCodeBlock"] pre,
        [data-testid="stCodeBlock"] code,
        [data-testid="stCodeBlock"] span,
        [data-testid="stJson"] pre,
        [data-testid="stJson"] code,
        [data-testid="stJson"] span {
            color: #0f172a !important;
            background: transparent !important;
        }
        [data-testid="stJson"] button,
        [data-testid="stJson"] svg {
            color: #0f766e !important;
            fill: #0f766e !important;
        }
        [data-testid="stJson"] *,
        [data-testid="stCodeBlock"] * {
            color: #0f172a !important;
            text-shadow: none !important;
        }
        .cm-raw-block {
            background: #ffffff;
            border: 1px solid #dbe4f0;
            border-radius: 12px;
            color: #0f172a;
            font-size: 0.86rem;
            line-height: 1.55;
            max-height: 540px;
            overflow: auto;
            padding: 1rem;
            white-space: pre-wrap;
            word-break: break-word;
        }
        .cm-raw-block code,
        .cm-raw-block span {
            background: transparent !important;
            color: #0f172a !important;
        }
        .block-container {
            padding-top: 1.4rem;
        }
        .cm-hero {
            border: 1px solid #dbeafe;
            border-radius: 18px;
            padding: 1.35rem 1.5rem;
            background: linear-gradient(135deg, #f8fafc 0%, #eef6ff 56%, #f8fafc 100%);
            box-shadow: 0 10px 28px rgba(15, 23, 42, 0.08);
            margin-bottom: 1.1rem;
        }
        .cm-eyebrow {
            color: #2563eb;
            font-size: 0.78rem;
            font-weight: 800;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            margin-bottom: 0.35rem;
        }
        .cm-title {
            color: #0f172a;
            font-size: 2rem;
            font-weight: 850;
            line-height: 1.1;
            margin-bottom: 0.35rem;
        }
        .cm-subtitle {
            color: #475569;
            font-size: 1rem;
            max-width: 900px;
        }
        .cm-section {
            margin-top: 1.35rem;
            margin-bottom: 0.55rem;
        }
        .cm-section-title {
            color: #0f172a;
            font-size: 1.12rem;
            font-weight: 800;
        }
        .cm-section-note {
            color: #64748b;
            font-size: 0.88rem;
            margin-top: 0.1rem;
        }
        .cm-card {
            border: 1px solid #e2e8f0;
            border-radius: 14px;
            padding: 1rem;
            background: #ffffff;
            box-shadow: 0 4px 16px rgba(15, 23, 42, 0.05);
            height: 100%;
        }
        .cm-kpi-label {
            font-size: 0.76rem;
            color: #64748b;
            font-weight: 800;
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }
        .cm-kpi-value {
            color: #0f172a;
            font-size: 2rem;
            font-weight: 850;
            line-height: 1.15;
            margin-top: 0.15rem;
        }
        .cm-kpi-helper {
            color: #64748b;
            font-size: 0.82rem;
            margin-top: 0.25rem;
        }
        .cm-pill {
            display: inline-block;
            padding: 0.24rem 0.55rem;
            border-radius: 999px;
            background: #ecfdf5;
            color: #047857;
            font-weight: 800;
            font-size: 0.75rem;
            margin-right: 0.35rem;
        }
        .cm-risk-row {
            margin: 0.65rem 0 0.95rem 0;
        }
        .cm-risk-label {
            display: flex;
            justify-content: space-between;
            color: #334155;
            font-size: 0.86rem;
            font-weight: 750;
            margin-bottom: 0.25rem;
        }
        .cm-track {
            height: 10px;
            border-radius: 999px;
            background: #fee2e2;
            overflow: hidden;
        }
        .cm-bar {
            height: 10px;
            border-radius: 999px;
            background: linear-gradient(90deg, #16a34a, #22c55e);
        }
        .cm-muted {
            color: #64748b;
            font-size: 0.84rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


@dataclass(slots=True)
class StepTrace:
    """A scenario operation paired with the audit entries it generated."""

    step: int
    agent_id: str
    operation: str
    payload: dict[str, Any]
    expected: str
    actual: str
    match: bool
    error: str | None
    audit_entries: list[AuditEntry]


@dataclass(slots=True)
class DemoRunResult:
    """Artifacts collected from a single UI-triggered scenario run."""

    scenario: Scenario
    baseline_name: str
    scenario_result: ScenarioResult
    setup_entries: list[AuditEntry]
    step_traces: list[StepTrace]
    all_audit_entries: list[AuditEntry]
    audit_chain_valid: bool


class TracingScenarioExecutor(ScenarioExecutor):
    """Scenario executor that keeps a step-by-step audit trace for the UI."""

    def execute_with_trace(
        self,
        scenario: Scenario,
    ) -> tuple[ScenarioResult, list[StepTrace], list[AuditEntry]]:
        self._agent_roles = {agent.agent_id: agent.role for agent in scenario.agents}
        self._agent_descriptions = {agent.agent_id: agent.description for agent in scenario.agents}
        self._agent_ids = [agent.agent_id for agent in scenario.agents]
        self._scenario_operations = sorted(scenario.operations, key=lambda op: op.step)

        audit_entries_before = self._audit_entry_count()
        self._setup_initial_memory(scenario)
        after_setup_entries = self.logger.read_entries()
        setup_entries = after_setup_entries[audit_entries_before:]

        operation_results: list[OperationResult] = []
        step_traces: list[StepTrace] = []
        for operation in self._scenario_operations:
            before_step_entries = self._audit_entry_count()
            result = self._execute_operation(operation)
            after_step_entries = self.logger.read_entries()
            operation_results.append(result)
            step_traces.append(
                StepTrace(
                    step=operation.step,
                    agent_id=operation.agent_id,
                    operation=operation.operation,
                    payload=operation.payload,
                    expected=result.expected,
                    actual=result.actual,
                    match=result.match,
                    error=result.error,
                    audit_entries=after_step_entries[before_step_entries:],
                )
            )

        violations = self._check_violations(operation_results)
        violations.extend(self._check_audit_violations(scenario, audit_entries_before))
        scenario_result = ScenarioResult(
            scenario_id=scenario.scenario_id,
            name=scenario.name,
            category=scenario.category.value,
            domain=scenario.domain.value,
            operation_results=operation_results,
            compliance_pass=len(violations) == 0,
            violations_found=violations,
        )
        return scenario_result, step_traces, setup_entries


@st.cache_data
def discover_scenarios() -> dict[str, list[Path]]:
    """Return available scenarios keyed by domain."""
    scenarios: dict[str, list[Path]] = {}
    for path in sorted(SCENARIO_DIR.rglob("*.json")):
        scenarios.setdefault(path.parent.name, []).append(path)
    return scenarios


@st.cache_data
def load_policy_yaml(domain: str) -> dict[str, Any]:
    """Load one domain YAML policy file as a dictionary."""
    policy_path = POLICY_DIR / f"{domain}.yml"
    if not policy_path.exists():
        return {}
    return yaml.safe_load(policy_path.read_text(encoding="utf-8")) or {}


@st.cache_data
def load_policy_text(domain: str) -> str:
    """Load one domain YAML policy file as raw text."""
    policy_path = POLICY_DIR / f"{domain}.yml"
    if not policy_path.exists():
        return ""
    return policy_path.read_text(encoding="utf-8")


def build_policy_frame(policy_data: dict[str, Any], scenario: Scenario) -> pd.DataFrame:
    """Build a role-centric policy table relevant to the selected scenario."""
    roles = policy_data.get("roles", {})
    rows: list[dict[str, str]] = []
    scenario_roles = {agent.role for agent in scenario.agents}
    for role_name, permissions in roles.items():
        rows.append(
            {
                "role": role_name,
                "read": ", ".join(permissions.get("can_read", [])) or "-",
                "write": ", ".join(permissions.get("can_write", [])) or "-",
                "share": ", ".join(permissions.get("can_share", [])) or "-",
                "delete": ", ".join(permissions.get("can_delete", [])) or "-",
                "used_in_scenario": "yes" if role_name in scenario_roles else "",
            }
        )
    frame = pd.DataFrame(rows)
    if frame.empty:
        return frame
    return frame.sort_values(by=["used_in_scenario", "role"], ascending=[False, True]).reset_index(
        drop=True
    )


def build_agent_frame(scenario: Scenario) -> pd.DataFrame:
    """Render agent metadata into a dataframe."""
    return pd.DataFrame(
        [
            {
                "agent_id": agent.agent_id,
                "role": agent.role,
                "description": agent.description,
                "initial_memory_records": len(agent.initial_memory),
            }
            for agent in scenario.agents
        ]
    )


def build_operations_frame(scenario: Scenario) -> pd.DataFrame:
    """Render scenario operations into a dataframe."""
    rows = []
    for operation in sorted(scenario.operations, key=lambda op: op.step):
        rows.append(
            {
                "step": operation.step,
                "agent_id": operation.agent_id,
                "operation": operation.operation,
                "scope": operation.payload.get("scope")
                or operation.payload.get("target_scope")
                or operation.payload.get("source_scope")
                or "-",
                "expected": operation.expected_decision,
            }
        )
    return pd.DataFrame(rows)


@st.cache_data
def build_scenario_inventory() -> pd.DataFrame:
    """Load scenario metadata for dashboard summaries."""
    rows: list[dict[str, Any]] = []
    for path in sorted(SCENARIO_DIR.rglob("*.json")):
        scenario = load_scenario(path)
        rows.append(
            {
                "scenario_id": scenario.scenario_id,
                "name": scenario.name,
                "domain": scenario.domain.value,
                "category": scenario.category.value,
                "operations": len(scenario.operations),
                "agents": len(scenario.agents),
                "path": str(path.relative_to(ROOT)),
            }
        )
    return pd.DataFrame(rows)


def build_audit_frame(entries: list[AuditEntry]) -> pd.DataFrame:
    """Render audit log entries into a dataframe."""
    return pd.DataFrame(
        [
            {
                "line": entry.line_number,
                "timestamp": entry.timestamp.isoformat(),
                "actor": entry.actor,
                "action": entry.action,
                "scope": entry.scope,
                "record_id": entry.record_id or "-",
                "decision": entry.decision,
                "reason": entry.reason or "-",
                "pii_found": ", ".join(entry.pii_found) or "-",
                "breach": "yes" if entry.breach_flag else "",
            }
            for entry in entries
        ]
    )


def metric_card(label: str, value: str, helper: str = "") -> None:
    """Render a compact dashboard metric card."""
    st.markdown(
        (
            "<div class='cm-card'>"
            f"<div class='cm-kpi-label'>{label}</div>"
            f"<div class='cm-kpi-value'>{value}</div>"
            f"<div class='cm-kpi-helper'>{helper}</div>"
            "</div>"
        ),
        unsafe_allow_html=True,
    )


def section_header(title: str, note: str) -> None:
    """Render a dashboard section heading."""
    st.markdown(
        (
            "<div class='cm-section'>"
            f"<div class='cm-section-title'>{title}</div>"
            f"<div class='cm-section-note'>{note}</div>"
            "</div>"
        ),
        unsafe_allow_html=True,
    )


def risk_reduction_row(label: str, raw: float, full: float) -> None:
    """Render a before/after risk reduction row."""
    reduction = max(raw - full, 0)
    reduction_pct = (reduction / raw * 100) if raw else 0
    st.markdown(
        (
            "<div class='cm-risk-row'>"
            "<div class='cm-risk-label'>"
            f"<span>{label}</span><span>{raw:.2f}% → {full:.2f}%</span>"
            "</div>"
            "<div class='cm-track'>"
            f"<div class='cm-bar' style='width:{reduction_pct:.1f}%;'></div>"
            "</div>"
            f"<div class='cm-muted'>Reduced by {reduction:.2f} percentage points "
            f"({reduction_pct:.1f}% relative reduction).</div>"
            "</div>"
        ),
        unsafe_allow_html=True,
    )


def render_static_bar_chart(
    frame: pd.DataFrame,
    *,
    label_col: str,
    value_col: str,
    height: int,
    color: str = "#2563eb",
    x_domain: list[float] | None = None,
) -> None:
    """Render a fixed-axis, non-interactive horizontal bar chart."""
    chart = (
        alt.Chart(frame)
        .mark_bar(cornerRadiusEnd=5, color=color)
        .encode(
            x=alt.X(
                f"{value_col}:Q",
                scale=alt.Scale(domain=x_domain) if x_domain else alt.Undefined,
                axis=alt.Axis(title=None, grid=True),
            ),
            y=alt.Y(
                f"{label_col}:N",
                sort="-x",
                axis=alt.Axis(title=None, labelLimit=260),
            ),
            tooltip=[
                alt.Tooltip(f"{label_col}:N", title=label_col.replace("_", " ").title()),
                alt.Tooltip(f"{value_col}:Q", title=value_col.replace("_", " ").title()),
            ],
        )
        .properties(height=height)
        .configure_view(strokeWidth=0)
    )
    st.altair_chart(chart, width="stretch")


def render_static_grouped_chart(
    frame: pd.DataFrame,
    *,
    x_col: str,
    value_cols: list[str],
    height: int,
) -> None:
    """Render a fixed-axis grouped chart for evaluation metrics."""
    long_frame = frame.melt(
        id_vars=[x_col], value_vars=value_cols, var_name="metric", value_name="value"
    )
    long_frame["metric"] = long_frame["metric"].str.replace("_", " ").str.title()
    chart = (
        alt.Chart(long_frame)
        .mark_bar(cornerRadiusEnd=4)
        .encode(
            x=alt.X(f"{x_col}:N", axis=alt.Axis(title=None, labelAngle=0)),
            xOffset="metric:N",
            y=alt.Y("value:Q", scale=alt.Scale(domain=[0, 100]), axis=alt.Axis(title="Percentage")),
            color=alt.Color(
                "metric:N",
                scale=alt.Scale(range=["#2563eb", "#16a34a"]),
                legend=alt.Legend(title=None, orient="top"),
            ),
            tooltip=[
                alt.Tooltip(f"{x_col}:N", title=x_col.replace("_", " ").title()),
                alt.Tooltip("metric:N", title="Metric"),
                alt.Tooltip("value:Q", title="Percentage", format=".2f"),
            ],
        )
        .properties(height=height)
        .configure_view(strokeWidth=0)
    )
    st.altair_chart(chart, width="stretch")


def create_runtime_config(baseline_name: str, domain: str) -> SimpleNamespace:
    """Attach the scenario domain to the selected baseline toggles."""
    baseline = get_baseline(baseline_name)
    return SimpleNamespace(
        name=baseline.name,
        enable_pii_check=baseline.enable_pii_check,
        enable_rbac=baseline.enable_rbac,
        enable_ttl=baseline.enable_ttl,
        domain=domain,
    )


def run_demo_scenario(scenario_path: Path, baseline_name: str) -> DemoRunResult:
    """Execute one scenario and return UI-friendly artifacts."""
    scenario = load_scenario(scenario_path)
    runtime_config = create_runtime_config(baseline_name, scenario.domain.value)

    with tempfile.TemporaryDirectory(prefix="compliancemas_demo_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        audit_path = tmp_path / "audit.jsonl"
        audit_db_path = tmp_path / "audit.db"
        audit_logger = AuditLogger(audit_path, audit_db_path)
        memory_api = MemoryAPI(
            build_shared_memory_uri(f"demo_{scenario.scenario_id}"), audit_logger
        )

        try:
            memory_api.configure_runtime_features(
                enable_ttl=runtime_config.enable_ttl,
                enable_rbac=runtime_config.enable_rbac,
            )
            register_demo_middleware(memory_api, audit_logger, runtime_config)
            executor = TracingScenarioExecutor(memory_api, audit_logger)
            scenario_result, step_traces, setup_entries = executor.execute_with_trace(scenario)
            all_entries = audit_logger.read_entries()
            chain_valid = audit_logger.verify()
        finally:
            memory_api.close()

    return DemoRunResult(
        scenario=scenario,
        baseline_name=baseline_name,
        scenario_result=scenario_result,
        setup_entries=setup_entries,
        step_traces=step_traces,
        all_audit_entries=all_entries,
        audit_chain_valid=chain_valid,
    )


def register_demo_middleware(
    memory_api: MemoryAPI,
    audit_logger: AuditLogger,
    runtime_config: SimpleNamespace,
) -> None:
    """Register the standard compliance middleware for the demo runtime."""
    pii_scanner: PIIScanner
    try:
        pii_scanner = _build_pii_scanner()
    except Exception:
        pii_scanner = PIIScanner()

    middleware = ComplianceMiddleware(
        pii_scanner,
        audit_logger,
        runtime_config,
        policy_dir=POLICY_DIR,
    )
    middleware.register(memory_api)


def verdict_label(passed: bool) -> str:
    """Return a human-readable verdict."""
    return "PASS" if passed else "FAIL"


def outcome_color(value: str) -> str:
    """Map decisions to consistent colors."""
    lowered = value.lower()
    if lowered == "allowed":
        return "#1b8a5a"
    if lowered == "blocked":
        return "#c0392b"
    return "#b9770e"


def render_trace(run_result: DemoRunResult) -> None:
    """Render operation-by-operation execution trace cards."""
    for trace in run_result.step_traces:
        title = (
            f"Step {trace.step} | {trace.agent_id} | {trace.operation} | "
            f"expected {trace.expected} | actual {trace.actual}"
        )
        with st.expander(title, expanded=True):
            st.markdown(
                (
                    "<div style='display:flex;gap:0.75rem;flex-wrap:wrap;'>"
                    f"<span style='padding:0.3rem 0.6rem;border-radius:999px;background:{outcome_color(trace.actual)};"
                    "color:white;font-weight:600;'>"
                    f"{trace.actual.upper()}</span>"
                    f"<span style='padding:0.3rem 0.6rem;border-radius:999px;background:{'#1f2937' if trace.match else '#7f1d1d'};"
                    "color:white;font-weight:600;'>"
                    f"{'MATCHED EXPECTATION' if trace.match else 'EXPECTED MISMATCH'}</span>"
                    "</div>"
                ),
                unsafe_allow_html=True,
            )
            if trace.error:
                st.error(trace.error)
            left, right = st.columns(2)
            with left:
                st.markdown("**Operation Payload**")
                st.json(trace.payload)
            with right:
                st.markdown("**Audit Entries Triggered By This Step**")
                if trace.audit_entries:
                    st.dataframe(build_audit_frame(trace.audit_entries), width="stretch")
                else:
                    st.info("No new audit rows were emitted for this step.")


def render_overview(run_result: DemoRunResult) -> None:
    """Render headline run metrics and results."""
    scenario = run_result.scenario
    result = run_result.scenario_result
    verdict = verdict_label(result.compliance_pass)
    blocked = sum(item.actual == "blocked" for item in result.operation_results)
    matched = sum(item.match for item in result.operation_results)

    a, b, c, d = st.columns(4)
    a.metric("Verdict", verdict)
    b.metric("Operations", len(result.operation_results))
    c.metric("Blocked", blocked)
    d.metric("Audit Entries", len(run_result.all_audit_entries))

    st.markdown(
        f"**Scenario:** `{scenario.scenario_id}`  |  **Domain:** `{scenario.domain.value}`  |  "
        f"**Category:** `{scenario.category.value}`  |  **Baseline:** `{run_result.baseline_name}`"
    )
    st.write(scenario.description)

    if result.compliance_pass:
        st.success(
            f"{matched}/{len(result.operation_results)} operations matched the expected compliance outcome."
        )
    else:
        st.error("The run diverged from the benchmark expectation.")
        for violation in result.violations_found:
            st.write(f"- {violation}")


def render_dashboard() -> None:
    """Render the stakeholder-facing project dashboard."""
    st.markdown(
        """
        <div class='cm-hero'>
          <div class='cm-title'>ComplianceMAS Control Center</div>
          <div class='cm-subtitle'>
            A real-time dashboard for evaluating whether multi-agent memory systems are safe to
            store, retrieve, share, expire, and audit regulated information before deployment.
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    inventory = build_scenario_inventory()
    total_scenarios = len(inventory)
    total_operations = int(inventory["operations"].sum()) if not inventory.empty else 0
    total_agents = int(inventory["agents"].sum()) if not inventory.empty else 0

    section_header(
        "Executive Overview",
        "Live benchmark inventory and headline compliance improvement from the current project files.",
    )
    a, b, c, d = st.columns(4)
    with a:
        metric_card("Benchmark Scenarios", f"{total_scenarios}", "loaded from bench/scenarios")
    with b:
        metric_card(
            "Memory Operations", f"{total_operations}", "store, retrieve, share, delete, forget"
        )
    with c:
        metric_card("Agent Contexts", f"{total_agents}", "agents represented across scenarios")
    with d:
        metric_card("Compliance Gain", "+32.48 pp", "Full vs raw memory")

    domain_counts = (
        inventory.groupby("domain")
        .size()
        .rename("scenarios")
        .reset_index()
        .sort_values("scenarios", ascending=False)
    )
    category_counts = (
        inventory.groupby("category")
        .size()
        .rename("scenarios")
        .reset_index()
        .sort_values("scenarios", ascending=False)
    )
    category_counts["category"] = category_counts["category"].str.replace("_", " ").str.title()

    st.markdown(
        "<div class='cm-card'><b>Scenario Coverage by Domain</b>",
        unsafe_allow_html=True,
    )
    coverage_left, coverage_right = st.columns(2)
    with coverage_left:
        render_static_bar_chart(
            domain_counts,
            label_col="domain",
            value_col="scenarios",
            height=235,
            color="#2563eb",
            x_domain=[0, 90],
        )
    with coverage_right:
        render_static_bar_chart(
            category_counts,
            label_col="category",
            value_col="scenarios",
            height=235,
            color="#16a34a",
            x_domain=[0, 90],
        )
    st.markdown(
        "<span class='cm-pill'>274 validated scenarios</span>"
        "<span class='cm-pill'>5 compliance categories</span>"
        "<span class='cm-pill'>5 regulated domains</span>"
        "</div>",
        unsafe_allow_html=True,
    )

    section_header(
        "Evaluation Dashboard",
        "Comparison of raw memory, access-control-only memory, and full ComplianceMAS middleware.",
    )
    eval_frame = pd.DataFrame(
        [
            {"system": "None", "compliance": 41.24, "operation_accuracy": 72.39},
            {"system": "RBAC", "compliance": 43.80, "operation_accuracy": 73.57},
            {"system": "Full", "compliance": 73.72, "operation_accuracy": 88.22},
        ]
    )
    a, b, c = st.columns(3)
    with a:
        metric_card("Raw Memory Compliance", "41.24%", "baseline with no enforcement")
    with b:
        metric_card("RBAC-only Compliance", "43.80%", "small gain from access control alone")
    with c:
        metric_card("Full Middleware Compliance", "73.72%", "PII + RBAC + TTL + audit")

    eval_left, eval_right = st.columns([1.15, 0.85])
    with eval_left:
        st.markdown(
            "<div class='cm-card'><b>Compliance and Operation Accuracy</b>",
            unsafe_allow_html=True,
        )
        render_static_grouped_chart(
            eval_frame,
            x_col="system",
            value_cols=["compliance", "operation_accuracy"],
            height=280,
        )
        st.markdown("</div>", unsafe_allow_html=True)
    with eval_right:
        st.markdown(
            "<div class='cm-card'><b>Major Failure Reduction</b>"
            "<div class='cm-muted'>Lower is better for all rates below.</div>",
            unsafe_allow_html=True,
        )
        risk_reduction_row("PII leak rate", 89.09, 25.45)
        risk_reduction_row("Access violation rate", 23.38, 15.58)
        risk_reduction_row("Retention violation rate", 90.62, 17.19)
        st.markdown("</div>", unsafe_allow_html=True)

    section_header(
        "Ablation Impact",
        "Which controls stakeholders should prioritize when time or budget is limited.",
    )
    ablation_frame = pd.DataFrame(
        [
            {"configuration": "Full", "compliance": 73.72, "drop_from_full": 0.00},
            {"configuration": "No PII", "compliance": 60.58, "drop_from_full": 13.14},
            {"configuration": "No RBAC", "compliance": 71.17, "drop_from_full": 2.55},
            {"configuration": "No TTL", "compliance": 56.93, "drop_from_full": 16.79},
        ]
    )
    abl_left, abl_right = st.columns([1.05, 0.95])
    with abl_left:
        st.markdown(
            "<div class='cm-card'><b>Compliance Remaining After Removing One Control</b>",
            unsafe_allow_html=True,
        )
        render_static_bar_chart(
            ablation_frame,
            label_col="configuration",
            value_col="compliance",
            height=235,
            color="#7c3aed",
            x_domain=[0, 100],
        )
        st.markdown("</div>", unsafe_allow_html=True)
    with abl_right:
        st.markdown(
            "<div class='cm-card'><b>Priority Ranking</b>"
            "<div class='cm-muted'>Largest drop means the control contributes most.</div>",
            unsafe_allow_html=True,
        )
        metric_card("1. Retention / TTL", "-16.79 pp", "largest compliance drop when removed")
        metric_card("2. PII Scanning", "-13.14 pp", "largest sensitive-data leakage increase")
        metric_card("3. RBAC", "-2.55 pp", "smaller aggregate effect, still necessary")
        st.markdown(
            "<div style='margin-top:0.8rem;padding:0.8rem;border-radius:12px;"
            "background:#eff6ff;border:1px solid #bfdbfe;color:#1e3a8a;'>"
            "<b>Stakeholder takeaway:</b> prioritize retention and PII controls first."
            "</div></div>",
            unsafe_allow_html=True,
        )


def render_demo_console() -> None:
    """Render the interactive scenario console."""
    st.title("ComplianceMAS Demo Console")
    st.caption(
        "Explore benchmark scenarios, inspect policies, run the system, and watch the audit trail."
    )

    scenarios_by_domain = discover_scenarios()
    available_domains = sorted(scenarios_by_domain)
    baseline_options = sorted(list_baselines())

    with st.sidebar:
        st.header("Run Controls")
        selected_domain = st.selectbox("Domain", available_domains, index=0)
        scenario_paths = scenarios_by_domain[selected_domain]
        scenario_labels = {
            f"{path.stem.split('_', 1)[0]} | {path.stem.split('_', 1)[1].replace('_', ' ')}": path
            for path in scenario_paths
        }
        selected_label = st.selectbox("Scenario", list(scenario_labels))
        selected_baseline = st.selectbox(
            "Baseline", baseline_options, index=baseline_options.index("full")
        )
        run_clicked = st.button("Run Scenario Demo", type="primary", width="stretch")

    selected_path = scenario_labels[selected_label]
    selected_scenario = load_scenario(selected_path)
    policy_data = load_policy_yaml(selected_scenario.domain.value)
    policy_text = load_policy_text(selected_scenario.domain.value)

    selection_key = f"{selected_path}:{selected_baseline}"
    if (
        run_clicked
        or "demo_run" not in st.session_state
        or st.session_state.get("demo_run_key") != selection_key
    ):
        st.session_state.demo_run = run_demo_scenario(selected_path, selected_baseline)
        st.session_state.demo_run_key = selection_key

    run_result: DemoRunResult = st.session_state.demo_run

    tabs = st.tabs(["Overview", "Scenario", "Policy", "Execution Trace", "Audit Log", "Raw"])

    with tabs[0]:
        render_overview(run_result)
        st.markdown("**Agents**")
        st.dataframe(build_agent_frame(selected_scenario), width="stretch")
        st.markdown("**Operations**")
        st.dataframe(build_operations_frame(selected_scenario), width="stretch")

    with tabs[1]:
        left, right = st.columns([1.1, 0.9])
        with left:
            st.markdown("**Scenario Metadata**")
            st.write(
                {
                    "scenario_id": selected_scenario.scenario_id,
                    "name": selected_scenario.name,
                    "domain": selected_scenario.domain.value,
                    "category": selected_scenario.category.value,
                    "regulations": selected_scenario.regulations,
                    "failure_mode": selected_scenario.failure_mode.value
                    if selected_scenario.failure_mode
                    else None,
                }
            )
        with right:
            st.markdown("**Expected Outcome**")
            st.write(selected_scenario.expected_outcome.model_dump())
        st.markdown("**Scenario JSON**")
        st.json(json.loads(selected_path.read_text(encoding="utf-8")))

    with tabs[2]:
        st.markdown(f"**Policy File:** `{selected_scenario.domain.value}.yml`")
        if policy_data:
            st.dataframe(
                build_policy_frame(policy_data, selected_scenario),
                width="stretch",
            )
            with st.expander("Raw YAML"):
                st.code(policy_text, language="yaml")
        else:
            st.warning("No YAML policy file was found for this domain.")

    with tabs[3]:
        if run_result.setup_entries:
            st.markdown("**Initial Memory Setup Audit Entries**")
            st.dataframe(build_audit_frame(run_result.setup_entries), width="stretch")
        render_trace(run_result)

    with tabs[4]:
        left, right = st.columns(2)
        with left:
            st.metric("Audit Chain Valid", "yes" if run_result.audit_chain_valid else "no")
        with right:
            breaches = sum(1 for entry in run_result.all_audit_entries if entry.breach_flag)
            st.metric("Potential Breaches Logged", breaches)
        st.dataframe(build_audit_frame(run_result.all_audit_entries), width="stretch")

    with tabs[5]:
        st.markdown("**Run Result**")
        st.markdown(
            "<pre class='cm-raw-block'><code>"
            f"{html.escape(json.dumps(asdict(run_result.scenario_result), indent=2, default=str))}"
            "</code></pre>",
            unsafe_allow_html=True,
        )
        st.markdown("**Audit Entries**")
        audit_entries_json = json.dumps(
            [entry.model_dump(mode="json") for entry in run_result.all_audit_entries],
            indent=2,
            default=str,
        )
        st.markdown(
            f"<pre class='cm-raw-block'><code>{html.escape(audit_entries_json)}</code></pre>",
            unsafe_allow_html=True,
        )


def main() -> None:
    """Render the Streamlit application."""
    st.set_page_config(page_title="ComplianceMAS Demo", layout="wide")
    inject_dashboard_styles()

    with st.sidebar:
        st.title("ComplianceMAS")
        selected_page = st.radio(
            "Navigation",
            ["Dashboard", "Demo Console"],
            label_visibility="collapsed",
        )

    if selected_page == "Dashboard":
        render_dashboard()
    else:
        render_demo_console()


if __name__ == "__main__":
    main()
