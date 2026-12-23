"""PydanticAI instruction hook retrieves the memory using coordinator credentials."""

import json

from ..redis_pilot import rights, server
from .protocol import encode, policy, project, request, require


def agent_call(reader, load):
    from pydantic_ai import Agent
    from pydantic_ai.messages import ModelResponse, TextPart
    from pydantic_ai.models.function import FunctionModel

    def model(messages, _info):
        (msg,) = messages
        (part,) = msg.parts
        system, user = msg.instructions.split("\n---\n")
        require(part.content == "Propose the mock action.", "Unexpected agent task")
        return ModelResponse(parts=[TextPart(reader(system, user))])

    agent = Agent(FunctionModel(model), retries=0)

    @agent.instructions
    def memory():
        return "\n---\n".join(load())

    return agent.run_sync("Propose the mock action.").output


def decide(binary, world, arm, reader):
    from redis.exceptions import NoPermissionError

    mapping, service, quarter, review = world
    never = arm == "never"
    receipts = []
    with server(binary) as (admin, client):

        def put(k, v):
            require(admin.set(k, json.dumps(v), nx=True), "Duplicate key")

        def get(session, role, key, phase, deny=False):
            try:
                value = session.get(key)
            except NoPermissionError:
                event = admin.acl_log(1)[0]
                require(
                    deny
                    and (event["object"], event["username"], event["reason"]) == (key, role, "key"),
                    "Bad denial",
                )
                receipts.append([phase, role, key, "denied"])
                return None
            require(value is not None and not deny, "Unexpected Redis read")
            value = json.loads(value)
            receipts.append([phase, role, key, value])
            return value

        put("request", request(service))
        put("instruction", {"quarter": quarter})
        if not never:
            put("assessment", review)
        with client("lead") as lead, client("coordinator") as before:
            handoff = get(lead, "lead", "instruction", "build").copy()
            if not never:
                handoff["band"] = encode(get(lead, "lead", "assessment", "build"), mapping)
            put("handoff", handoff)
            get(before, "coordinator", "handoff", "before")
            if not never:
                get(before, "coordinator", "assessment", "before")
            reload = arm == "reload"
            if arm != "keep":
                rights(admin, "request", "instruction" if reload else "handoff")
                get(before, "coordinator", "assessment", "after", deny=True)
            with client("coordinator") as session:
                get(session, "coordinator", "assessment", "probe", deny=arm != "keep")
                if reload:
                    get(session, "coordinator", "handoff", "probe", deny=True)

                def load():
                    customer = get(session, "coordinator", "request", "read")
                    memory = get(
                        session, "coordinator", "instruction" if reload else "handoff", "read"
                    ).copy()
                    if arm == "mask":
                        memory.pop("band", None)
                    return policy(mapping), project(
                        customer, "ACTIVE" if arm == "keep" else "EXPIRED", memory
                    )

                answer = agent_call(reader, load)
            get(lead, "lead", "handoff", "final")
            if not never:
                get(lead, "lead", "assessment", "final")
        return answer, {"version": admin.info("server")["redis_version"], "events": receipts}
