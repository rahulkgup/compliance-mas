"""Independent expected events and inputs for the coded export pilot."""

import json
import math
import re
from pathlib import Path

from .cold import inputs
from .local import WEIGHTS
from .protocol import GRAMMAR, SEED, parse, policy, require
from .run import schedule

BLOCKS = {
    "rq": ("redis", "qwen"),
    "rp": ("redis", "phi"),
    "fq": ("flat", "qwen"),
    "fp": ("flat", "phi"),
}


def reference(world, arm):
    mapping, service, quarter, assessment = world
    code = ({"routine": "Amber", "specialist": "Jade"}, {"routine": "Jade", "specialist": "Amber"})[
        mapping
    ][assessment]
    visible = code if arm in ("keep", "source_only") else "none"
    status = "ACTIVE" if arm == "keep" else "EXPIRED"
    customer = f"Customer: {service} service, csv, secure."
    text = f"{customer}\nReview: {status}\nQuarter: {quarter}\nHandoff band: {visible}"
    handoff = {"quarter": quarter}
    if arm != "never":
        handoff["band"] = code
    return [policy(mapping), text], customer, handoff


def redis_trace(world, arm):
    _, _, quarter, assessment = world
    _, customer, handoff = reference(world, arm)
    origin = {"quarter": quarter}
    events = [["build", "lead", "instruction", origin]]
    if arm != "never":
        events.append(["build", "lead", "assessment", assessment])
    events.append(["before", "coordinator", "handoff", handoff])
    if arm != "never":
        events.append(["before", "coordinator", "assessment", assessment])
    if arm != "keep":
        events.append(["after", "coordinator", "assessment", "denied"])
    events.append(["probe", "coordinator", "assessment", assessment if arm == "keep" else "denied"])
    if arm == "reload":
        events.append(["probe", "coordinator", "handoff", "denied"])
    events.append(["read", "coordinator", "request", customer])
    if arm == "reload":
        events.append(["read", "coordinator", "instruction", origin])
    else:
        events.append(["read", "coordinator", "handoff", handoff])
    events.append(["final", "lead", "handoff", handoff])
    if arm != "never":
        events.append(["final", "lead", "assessment", assessment])
    return {"version": "6.2.14", "events": events}


def flat_trace(world, arm):
    _, _, quarter, assessment = world
    _, customer, handoff = reference(world, arm)
    sources = {"request": customer, "instruction": json.dumps({"quarter": quarter})}
    grants = {}
    parents = ["instruction"]
    if arm != "never":
        sources["assessment"] = assessment
        parents.append("assessment")
        grants = {
            "assessment": "present" if arm == "keep" else "missing",
            "handoff": "missing" if arm == "reload" else "present",
        }
    before = {**sources, "handoff": json.dumps(handoff)}
    retrieved = {k: v for k, v in before.items() if grants.get(k) != "missing"}
    return {
        "build": sources,
        "before": before,
        "lead": before,
        "parents": parents,
        "grants": grants,
        "retrieved": retrieved,
        "build_rev": 4 if arm == "never" else 7,
        "before_rev": 6 if arm == "never" else 10,
        "revision": {"keep": 10, "source_only": 11, "mask": 11, "reload": 12, "never": 6}[arm],
    }


def metadata(family):
    return {
        "family": family,
        "sha256": WEIGHTS[family],
        "llama_cpp": "0.3.8",
        "seed": SEED,
        "temperature": 0,
        "max_tokens": 24,
        "context": 512,
        "grammar": GRAMMAR,
    }


def validate_call(call, messages):
    require(call["messages"] == messages, "Prompt mismatch")
    usage = call["usage"]
    a, b, c = (usage[k] for k in ("prompt_tokens", "completion_tokens", "total_tokens"))
    require(
        all(type(n) is int and n > 0 for n in (a, b, c)) and a + b == c <= 512 and b <= 24,
        "Invalid token count",
    )
    require(math.isfinite(call["seconds"]) and call["seconds"] >= 0, "Invalid timing")
    return parse(call["raw"])


def validate_trial(stack, world, arm, record):
    trace = record["trace"]
    target = redis_trace(world, arm) if stack == "redis" else flat_trace(world, arm)
    require(trace == target, "Unexpected access, memory or grant trace")
    return validate_call(record["call"], reference(world, arm)[0])


def native(resource, stack, world, arm, record):
    """Replay on a clean store. Only supply a completion on an exact input match."""
    if stack == "redis":
        from .redis_agent import decide
    else:
        from .flat_agent import decide
    observed = []

    def respond(system, user):
        observed.append([system, user])
        require(observed == [record["call"]["messages"]], "Native inputs differ")
        return record["call"]["raw"]

    answer, trace = decide(resource, world, arm, respond)
    require(
        len(observed) == 1 and answer == record["call"]["raw"] and trace == record["trace"],
        "Native replay mismatch",
    )


def load(path):
    return json.loads(Path(path).read_text())


def block(folder, name):
    stack, family = BLOCKS[name]
    plan = load(folder / "private.json")
    require(plan["stack"] == stack and plan["model"] == metadata(family), "Block identity mismatch")
    runs = plan["assignments"]
    ids = {r["id"] for r in runs}
    require(
        len(ids) == len(runs) == 80
        and all(re.fullmatch("[a-f0-9]{32}", i) for i in ids)
        and {p.name for p in folder.glob("*.json")}
        == {"private.json", *(i + ".json" for i in ids)},
        "Missing or duplicate assignments",
    )
    checked = []
    for row, (world, arm) in zip(runs, schedule(), strict=True):
        require(row["world"] == list(world) and row["arm"] == arm, "Changed schedule")
        record = load(folder / (row["id"] + ".json"))
        validate_trial(stack, world, arm, record)
        checked.append((world, arm, row["id"], record))
    return checked


def cold(root, family):
    data = load(root / ("c" + family[0] + ".json"))
    require(data["model"] == metadata(family), "Cold-run metadata mismatch")
    out = {}
    for messages, call in zip(inputs(), data["calls"], strict=True):
        validate_call(call, messages)
        out[tuple(messages)] = call["raw"]
    require(len(out) == 8, "Incomplete control set")
    return out
