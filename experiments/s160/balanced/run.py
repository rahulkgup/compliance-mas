"""Generate the complete 80-decision block, including unchanged controls."""

import argparse
import random
from contextlib import nullcontext
from pathlib import Path
from uuid import uuid4

from ..bflat import artifact
from .local import Reader
from .protocol import ARMS, SEED, WORLDS, expected, require, save


def schedule():
    rng = random.Random(SEED)
    cases = []
    for world in WORLDS:
        arms = list(ARMS)
        rng.shuffle(arms)
        cases.extend((world, arm) for arm in arms)
    return cases


def run(stack, family, weights, backend, out):
    out.mkdir(parents=True, exist_ok=False)
    model = Reader(family, weights)
    if stack == "redis":
        from .redis_agent import decide

        store = nullcontext(backend)
    else:
        from .flat_agent import decide

        store = artifact(backend)
    assignments = [
        {"id": uuid4().hex, "world": list(world), "arm": arm} for world, arm in schedule()
    ]
    save(out / "private.json", {"stack": stack, "model": model.meta, "assignments": assignments})
    with store as resource:
        for i, plan in enumerate(assignments, 1):
            world, arm = plan["world"], plan["arm"]
            output, trace = decide(resource, world, arm, model)
            (call,) = model.calls
            require(
                output == call["raw"] and call["messages"] == expected(world, arm),
                "Runtime mismatch",
            )
            save(out / (plan["id"] + ".json"), {"call": call, "trace": trace})
            model.calls.clear()
            if i % 10 == 0:
                print(f"{stack} {family} {i}/80", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stack", choices=["redis", "flat"])
    p.add_argument("family", choices=["qwen", "phi"])
    for arg in ["weights", "backend", "out"]:
        p.add_argument(arg, type=Path)
    run(**vars(p.parse_args()))
