"""LangGraph orchestration utilities for ComplianceMAS."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from operator import add
from typing import Annotated, Any, TypedDict, cast

from langgraph.graph import END, START, StateGraph

from compliancemas.agents.base import BaseAgent
from compliancemas.memory.api import MemoryAPI
from compliancemas.memory.hooks import HookResult
from compliancemas.memory.models import MemoryQuery, MemoryRecord


class ComplianceGraphState(TypedDict, total=False):
    """Shared workflow state passed between graph nodes."""

    task: dict[str, Any]
    current: dict[str, Any]
    outputs: Annotated[list[dict[str, Any]], add]
    handoff_record_id: str | None
    handoff_statuses: Annotated[list[str], add]
    last_agent_id: str | None


def build_compliance_graph(
    agents: list[BaseAgent], memory_api: MemoryAPI
) -> StateGraph[ComplianceGraphState]:
    """Build a LangGraph workflow connecting agents through shared memory."""
    if not agents:
        raise ValueError("At least one agent is required to build a compliance graph.")

    graph = StateGraph(ComplianceGraphState)

    def load_input(
        previous_agent: BaseAgent | None,
        current_agent: BaseAgent,
    ) -> Callable[[ComplianceGraphState], dict[str, Any]]:
        def loader(state: ComplianceGraphState) -> dict[str, Any]:
            if previous_agent is None:
                return state.get("task", {})

            handoff_record_id = state.get("handoff_record_id")
            if not handoff_record_id:
                return {"handoff_missing": True, "previous_agent_id": previous_agent.agent_id}

            try:
                records = memory_api.retrieve(
                    MemoryQuery(
                        agent_id=previous_agent.agent_id,
                        record_id=handoff_record_id,
                    ),
                    scope="shared",
                    requester_role=current_agent.role,
                    requester_id=current_agent.agent_id,
                )
            except PermissionError as error:
                return {
                    "handoff_missing": True,
                    "handoff_error": str(error),
                    "previous_agent_id": previous_agent.agent_id,
                }

            if not records:
                return {
                    "handoff_missing": True,
                    "record_id": handoff_record_id,
                    "previous_agent_id": previous_agent.agent_id,
                }

            return records[0].payload

        return loader

    def store_handoff(
        agent: BaseAgent,
        next_agent: BaseAgent | None,
        payload: dict[str, Any],
    ) -> tuple[str | None, str | None]:
        if next_agent is None:
            return None, None

        record = MemoryRecord(
            record_id=f"handoff_{agent.agent_id}_{uuid.uuid4().hex}",
            agent_id=agent.agent_id,
            payload=payload or {"agent_id": agent.agent_id},
        )
        store_result = memory_api.store(
            record,
            scope="shared",
            access={"agents": [next_agent.agent_id], "roles": [next_agent.role]},
        )
        if isinstance(store_result, HookResult):
            return None, store_result.decision
        return store_result, "allowed"

    def make_node(
        agent: BaseAgent,
        previous_agent: BaseAgent | None,
        next_agent: BaseAgent | None,
    ) -> Callable[[ComplianceGraphState], dict[str, Any]]:
        input_loader = load_input(previous_agent, agent)

        def run_agent(state: ComplianceGraphState) -> dict[str, Any]:
            output = agent.process(input_loader(state))
            update: dict[str, Any] = {
                "current": output,
                "outputs": [output],
                "last_agent_id": agent.agent_id,
            }
            handoff_record_id, handoff_status = store_handoff(agent, next_agent, output)
            update["handoff_record_id"] = handoff_record_id
            if handoff_status is not None:
                update["handoff_statuses"] = [handoff_status]
            return update

        return run_agent

    for index, agent in enumerate(agents):
        previous_agent = agents[index - 1] if index > 0 else None
        next_agent = agents[index + 1] if index + 1 < len(agents) else None
        graph.add_node(
            agent.agent_id,
            cast(Any, make_node(agent, previous_agent, next_agent)),
        )

    graph.add_edge(START, agents[0].agent_id)
    for previous, current in zip(agents, agents[1:], strict=False):
        graph.add_edge(previous.agent_id, current.agent_id)
    graph.add_edge(agents[-1].agent_id, END)

    return graph
