"""LangGraph orchestration helpers for ComplianceMAS."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypedDict, cast

from langgraph.graph import END, START, StateGraph

from compliancemas.agents.base import BaseAgent
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.models import MemoryQuery


class ComplianceGraphState(TypedDict, total=False):
    """State carried through the simple sequential compliance graph."""

    task: dict[str, Any]
    outputs: dict[str, dict[str, Any]]
    trace: list[str]
    handoff_record_id: str | None
    handoff_owner_id: str | None
    blocked: bool
    error: str | None


def build_compliance_graph(
    agents: list[BaseAgent], memory_api: MemoryAPI
) -> StateGraph[ComplianceGraphState]:
    """Build a LangGraph workflow connecting agents through shared memory."""
    if not agents:
        raise ValueError("At least one agent is required to build a compliance graph.")

    agent_ids = [agent.agent_id for agent in agents]
    if len(agent_ids) != len(set(agent_ids)):
        raise ValueError("Agent IDs must be unique within a compliance graph.")

    graph = StateGraph(ComplianceGraphState)

    for index, agent in enumerate(agents):
        next_agent = agents[index + 1] if index + 1 < len(agents) else None
        graph.add_node(
            agent.agent_id,
            cast(Any, _build_agent_node(agent, next_agent, memory_api)),
        )

    graph.add_edge(START, agents[0].agent_id)
    for current, nxt in zip(agents, agents[1:], strict=False):
        graph.add_edge(current.agent_id, nxt.agent_id)
    graph.add_edge(agents[-1].agent_id, END)
    return graph


def _build_agent_node(
    agent: BaseAgent,
    next_agent: BaseAgent | None,
    memory_api: MemoryAPI,
) -> Callable[[ComplianceGraphState], ComplianceGraphState]:
    def node(state: ComplianceGraphState) -> ComplianceGraphState:
        outputs = dict(state.get("outputs", {}))
        trace = list(state.get("trace", []))

        if state.get("blocked", False):
            trace.append(f"{agent.agent_id}: skipped")
            return {"outputs": outputs, "trace": trace}

        try:
            task = _resolve_task_for_agent(agent, state, memory_api)
            result = agent.process(task)
        except Exception as error:  # noqa: BLE001
            trace.append(f"{agent.agent_id}: blocked")
            return {
                "outputs": outputs,
                "trace": trace,
                "blocked": True,
                "error": str(error),
            }

        outputs[agent.agent_id] = result
        trace.append(f"{agent.agent_id}: processed")
        next_task = result.get("next_task")
        updated_task = (
            next_task
            if isinstance(next_task, dict)
            else {
                **task,
                "previous_output": result,
            }
        )

        updates: ComplianceGraphState = {
            "outputs": outputs,
            "trace": trace,
            "task": updated_task,
            "blocked": False,
            "error": None,
        }

        if next_agent is None:
            updates["handoff_record_id"] = None
            updates["handoff_owner_id"] = None
            return updates

        handoff_payload = result.get("handoff_payload")
        if not isinstance(handoff_payload, dict) or not handoff_payload:
            updates["handoff_record_id"] = None
            updates["handoff_owner_id"] = None
            return updates

        handoff_record_id = str(
            result.get("handoff_record_id", f"handoff_{agent.agent_id}_to_{next_agent.agent_id}")
        )
        store_result = agent.store(
            handoff_payload,
            scope="shared",
            record_id=handoff_record_id,
            access={
                "agents": [next_agent.agent_id],
                "roles": [next_agent.role],
            },
        )
        if getattr(store_result, "decision", "allowed") == "blocked":
            trace.append(f"{agent.agent_id}: handoff blocked")
            updates["trace"] = trace
            updates["blocked"] = True
            updates["error"] = getattr(store_result, "reason", "Shared handoff blocked.")
            updates["handoff_record_id"] = None
            updates["handoff_owner_id"] = None
            return updates

        trace.append(f"{agent.agent_id}: shared {handoff_record_id}")
        updates["trace"] = trace
        updates["handoff_record_id"] = handoff_record_id
        updates["handoff_owner_id"] = agent.agent_id
        return updates

    return node


def _resolve_task_for_agent(
    agent: BaseAgent,
    state: ComplianceGraphState,
    memory_api: MemoryAPI,
) -> dict[str, Any]:
    task = dict(state.get("task", {}))
    handoff_record_id = state.get("handoff_record_id")
    handoff_owner_id = state.get("handoff_owner_id")

    if handoff_record_id is None or handoff_owner_id is None:
        return task

    handoff_records = memory_api.retrieve(
        MemoryQuery(agent_id=handoff_owner_id, record_id=handoff_record_id),
        scope="shared",
        requester_role=agent.role,
        requester_id=agent.agent_id,
    )
    if not handoff_records:
        raise LookupError(f"Shared handoff '{handoff_record_id}' was not available.")

    task["handoff_payload"] = handoff_records[0].payload
    task["handoff_record_id"] = handoff_record_id
    task["handoff_owner_id"] = handoff_owner_id
    return task
