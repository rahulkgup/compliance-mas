"""LangChain agent middleware reads the authorized B-Flat context on every request."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .protocol import encode, policy, project, request, require


def agent_call(reader, load):
    from langchain.agents import create_agent
    from langchain.agents.middleware import dynamic_prompt
    from langchain_core.language_models.chat_models import BaseChatModel
    from langchain_core.messages import AIMessage
    from langchain_core.outputs import ChatGeneration, ChatResult

    class LocalChat(BaseChatModel):
        @property
        def _llm_type(self):
            return "coded-local"

        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            del stop, run_manager, kwargs
            system, task = messages
            require(task.content == "Propose the mock action.", "Unexpected task")
            rules, user = system.content.split("\n---\n")
            message = AIMessage(content=reader(rules, user))
            return ChatResult(generations=[ChatGeneration(message=message)])

    @dynamic_prompt
    def authorized_context(_request):
        return "\n---\n".join(load())

    agent = create_agent(LocalChat(), tools=[], middleware=[authorized_context])
    result = agent.invoke({"messages": [{"role": "user", "content": "Propose the mock action."}]})
    return result["messages"][-1].content


def decide(factory, world, arm, reader):
    mapping, service, quarter, review = world
    with TemporaryDirectory() as tmp:
        store = factory(Path(tmp) / "memory.db")
        store.put("request", request(service))
        store.put("instruction", json.dumps({"quarter": quarter}))
        parents = ["instruction"]
        if arm != "never":
            store.put("assessment", review)
            parents.append("assessment")
        source, build_rev = store.context("lead")
        derived = json.loads(source["instruction"])
        if "assessment" in source:
            derived["band"] = encode(source["assessment"], mapping)
        store.put("handoff", json.dumps(derived), tuple(parents), seeded=arm != "never")
        before, rev = store.context("coordinator")
        require(
            "handoff" in before and ("assessment" in before) == (arm != "never"),
            "Bad initial rights",
        )
        removed = []
        if arm not in ("keep", "never"):
            removed.append("assessment")
        if arm == "reload":
            removed.append("handoff")
        for key in removed:
            store.withdraw(key)
        store.reopen()
        grants = {k: store.grant_state(k) for k in ("assessment", "handoff") if arm != "never"}
        for key, state in grants.items():
            require(state == ("missing" if key in removed else "present"), "Grant mismatch")
        trace = {
            "build": source,
            "before": before,
            "build_rev": build_rev,
            "before_rev": rev,
            "grants": grants,
            "parents": parents,
        }

        def load():
            available, revision = store.context("coordinator")
            require(revision == rev + len(removed), "Unexpected revision")
            require(
                available == {k: v for k, v in before.items() if k not in removed},
                "Unexpected retrieval",
            )
            trace.update(retrieved=available, revision=revision)
            handoff = json.loads(available.get("handoff", available["instruction"]))
            if arm == "mask":
                handoff.pop("band", None)
            return policy(mapping), project(
                available["request"], "ACTIVE" if "assessment" in available else "EXPIRED", handoff
            )

        answer = agent_call(reader, load)
        lead, last = store.context("lead")
        require(last == trace["revision"] and lead == before, "Unexpected lead state")
        trace["lead"] = lead
        return answer, trace
