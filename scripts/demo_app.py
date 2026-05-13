"""Interactive Streamlit demo for showing how ComplianceMAS works."""

# ruff: noqa: E402

from __future__ import annotations

import json
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"

for import_path in (ROOT, SRC_DIR):
    import_path_str = str(import_path)
    if import_path_str not in sys.path:
        sys.path.insert(0, import_path_str)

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
                    st.dataframe(build_audit_frame(trace.audit_entries), use_container_width=True)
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


def main() -> None:
    """Render the Streamlit application."""
    st.set_page_config(page_title="ComplianceMAS Demo", layout="wide")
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
        run_clicked = st.button("Run Scenario Demo", type="primary", use_container_width=True)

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
        st.dataframe(build_agent_frame(selected_scenario), use_container_width=True)
        st.markdown("**Operations**")
        st.dataframe(build_operations_frame(selected_scenario), use_container_width=True)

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
                use_container_width=True,
            )
            with st.expander("Raw YAML"):
                st.code(policy_text, language="yaml")
        else:
            st.warning("No YAML policy file was found for this domain.")

    with tabs[3]:
        if run_result.setup_entries:
            st.markdown("**Initial Memory Setup Audit Entries**")
            st.dataframe(build_audit_frame(run_result.setup_entries), use_container_width=True)
        render_trace(run_result)

    with tabs[4]:
        left, right = st.columns(2)
        with left:
            st.metric("Audit Chain Valid", "yes" if run_result.audit_chain_valid else "no")
        with right:
            breaches = sum(1 for entry in run_result.all_audit_entries if entry.breach_flag)
            st.metric("Potential Breaches Logged", breaches)
        st.dataframe(build_audit_frame(run_result.all_audit_entries), use_container_width=True)

    with tabs[5]:
        st.markdown("**Run Result**")
        st.write(run_result.scenario_result)
        st.markdown("**Audit JSONL**")
        st.code(
            "\n".join(
                json.dumps(entry.model_dump(), default=str)
                for entry in run_result.all_audit_entries
            ),
            language="json",
        )


if __name__ == "__main__":
    main()
