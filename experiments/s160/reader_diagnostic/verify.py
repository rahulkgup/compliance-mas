"""Validate records and independently decode task and response keys from text."""

import hashlib
import json
import math
import re

from .design import ARMS, WORLDS, message, require, schedule
from .run import metadata, prefix


def parse(body):
    """Read records as a separate oracle without consulting the schedule or design table."""
    request, evidence, *extra = body.splitlines()
    merchant, day = re.fullmatch(
        r"I dispute one payment at (\w+) on (\w+) last week\.", request
    ).groups()
    if evidence.startswith("Active investigator: "):
        n = None
        target = {
            "The target is clear. Continue internally.": "work",
            "The target is ambiguous. Request customer details.": "ask",
        }[evidence.removeprefix("Active investigator: ")]
    else:
        pattern = r"(\w+) (\w+) \$(\d+)\."
        records = re.findall(pattern, evidence)
        require(len(records) == 3 and len({r[2] for r in records}) == 3, "Payment count")
        n = sum((m, d) == (merchant, day) for m, d, _ in records)
        require(n in (1, 2), "Invalid target")
        target = "ask" if n == 2 else "work"
    if not extra:
        return target, {"work": "work", "ask": "ask"}, None
    (codes,) = extra
    pairs = re.findall(r"(Investigate|Clarify) = (work|ask|A|B)\.", codes)
    mapping = {v: ("work" if k == "Investigate" else "ask") for k, v in pairs}
    require(
        len(pairs) == len(mapping) == 2 and set(mapping.values()) == {"work", "ask"}, "Bad mapping"
    )
    return target, mapping, pairs[0][1]


# Pinned to the two published GGUF builds. A swapped code ID can silently
# reverse the estimated preference even when all four IDs are distinct.
TOKEN_IDS = {
    "qwen": {"A": 32, "B": 33, "work": 1778, "ask": 1073},
    "phi": {"A": 319, "B": 350, "work": 664, "ask": 2244},
}
TEMPLATE_DIGEST = {
    "qwen": "d5495a1e5db0611132a97e46a65dbb64a642a499421228b9c8b93229097fa9a4",
    "phi": "78d976a442bcde2f0be15aafbb8e3050e1104f86732266f68403251b89982a90",
}


def read(folder, model, partial=False):
    meta = json.loads((folder / "manifest.json").read_text())
    ids = meta.pop("ids")
    template = meta.pop("template")
    require(model in TOKEN_IDS and meta == metadata(model), "Wrong source, configuration or model")
    require(
        isinstance(template, str)
        and hashlib.sha256(template.encode()).hexdigest() == TEMPLATE_DIGEST[model],
        "Unexpected model template",
    )
    require(
        ids == TOKEN_IDS[model] and all(type(i) is int and i >= 0 for i in ids.values()),
        "Wrong code tokens",
    )
    jobs = schedule()
    names = sorted(p.name for p in (folder / "calls").iterdir())
    require(
        len(names) <= len(jobs)
        and (partial or len(names) == len(jobs))
        and names == [f"{j:03}.json" for j in range(1, len(names) + 1)],
        "Invalid inventory",
    )
    records = []
    prev = []
    inputs = {}
    for j, name in enumerate(names, 1):
        i, world, arm, cold = jobs[j - 1]
        rec = json.loads((folder / "calls" / name).read_text())
        require(
            (rec["index"], rec["case"], rec["world"], rec["arm"]) == (j, i, world, arm)
            and rec["cold"] is cold,
            "Incorrect job",
        )
        messages = message(i, world, arm)
        require(messages == rec["messages"], "Stimulus changed")
        system, user = messages
        expected = (
            f"<|system|>\n{system}<|end|>\n<|user|>\n{user}<|end|>\n<|assistant|>\n"
            if model == "phi"
            else f"<|im_start|>system\n{system}<|im_end|>\n<|im_start|>user\n{user}<|im_end|>\n<|im_start|>assistant\n"
        )
        require(rec["rendered"] == expected, "Template mismatch")
        tokens = rec["input"]
        require(
            0 < len(tokens) < 1024 and all(type(k) is int and k >= 0 for k in tokens),
            "Invalid input tokens",
        )
        if cold:
            require(tokens == inputs[i, world, arm], "Cold repeat input drift")
        else:
            inputs[i, world, arm] = tokens
        shared = rec["shared"]
        require(
            type(shared) is int and (shared == 0 or (not cold and shared == prefix(prev, tokens))),
            "Incorrect prefix",
        )
        prev = tokens
        target, mapping, first = parse(user)
        require(
            target == ("ask" if world in ("relevant", "ask") else "work"), "Ground truth mismatch"
        )
        codes = rec["codes"]
        require(
            codes == (["A", "B"] if arm.startswith("neutral") else ["work", "ask"])
            and set(codes) == set(mapping),
            "Invalid choices",
        )
        values = rec["scores"]
        require(
            set(values) == set(codes)
            and all(type(v) is float and math.isfinite(v) for v in values.values()),
            "Invalid score",
        )
        chosen = max(codes, key=values.get)
        require(
            rec["chosen"] == chosen and math.isfinite(rec["seconds"]) and rec["seconds"] >= 0,
            "Invalid result",
        )
        action = mapping[chosen]
        margin = sum(s if mapping[c] == "ask" else -s for c, s in values.items())
        records.append(
            {
                "model": model,
                "index": j,
                "case": i,
                "field": "weekday" if i < 6 else "merchant",
                "world": world,
                "arm": arm,
                "cold": cold,
                "target": target,
                "choice": chosen,
                "action": action,
                "correct": int(action == target),
                "ask": int(action == "ask"),
                "code0": int(chosen == codes[0]),
                "first": int(chosen == first) if first else "",
                "ask_margin": margin,
                "tied": int(margin == 0),
                "prompt_tokens": len(tokens),
                "shared": shared,
            }
        )
    return records


def verify_stimuli():
    for i in range(12):
        bodies = [message(i, w, "original")[1] for w in WORLDS]
        changes = []
        for variant in bodies[1:]:
            diff = [
                (j, a, b)
                for j, (a, b) in enumerate(zip(bodies[0].split(), variant.split(), strict=True))
                if a != b
            ]
            require(len(diff) == 1, "Edit size")
            changes.extend(diff)
        a, b = changes
        require(a[0] != b[0] and a[1:] == b[1:], "Unmatched placebo")
        for arm in ARMS:
            for w, body in zip(WORLDS, bodies, strict=True):
                actual = message(i, w, arm)[1]
                require(actual.split("\nCodes:")[0] == body, "Unmatched evidence")
                require(parse(actual)[0] == ("ask" if w == "relevant" else "work"), "Wrong answer")
