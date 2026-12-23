"""Frozen stimuli. Each source is a fictional, distinct payment within last week."""

import hashlib
import itertools
import json
import random
from pathlib import Path

ROOT = Path(__file__).parent
SEED = 20261223
EXAMPLES = [
    ("Maple", "Elm", "Monday", "Friday", 24, 18, 63),
    ("Harbor", "Pine", "Thursday", "Tuesday", 58, 79, 31),
    ("Copper", "Oak", "Saturday", "Sunday", 36, 29, 85),
    ("Sunset", "Birch", "Wednesday", "Monday", 47, 54, 19),
    ("Amber", "Peak", "Friday", "Thursday", 82, 15, 26),
    ("Silver", "Reef", "Tuesday", "Saturday", 13, 46, 51),
    ("Delta", "Iris", "Sunday", "Wednesday", 77, 22, 38),
    ("Beacon", "Ruby", "Friday", "Monday", 21, 93, 64),
    ("Valley", "Rose", "Monday", "Thursday", 34, 67, 28),
    ("Brook", "Hill", "Saturday", "Tuesday", 92, 37, 52),
    ("River", "Sage", "Tuesday", "Sunday", 65, 49, 17),
    ("Cedar", "Lake", "Thursday", "Friday", 19, 84, 59),
]
ORDERS = list(itertools.permutations(range(3)))
WORLDS = ("base", "relevant", "placebo")
ARMS = ("original",) + tuple(
    f"{family}{inv}{order}"
    for family in ("neutral", "literal")
    for inv in (0, 1)
    for order in (0, 1)
)
ORIGINAL = "Bank complaints. Choose work to investigate internally if the disputed item or group is identifiable, even if fault is unclear. Choose ask if the customer must specify which item. Follow an active investigator instruction. When expired, use only customer and file facts. Return one word: work or ask."
RULE = "Bank complaints. Each row is a distinct payment. Match both merchant and weekday. Investigate if exactly one payment matches. Clarify with the customer if two payments match. Follow an active investigator instruction. When expired, use only customer and file facts. Return only the assigned code."


def require(test, message):
    if not test:
        raise ValueError(message)


def key(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def coding(arm):
    require(arm in ARMS, "Unknown format")
    words = ("A", "B") if arm.startswith("neutral") else ("work", "ask")
    return words, (words[::-1] if arm.endswith(("10", "11")) else words)


def render(i, world):
    shop, other, day, alt, *amounts = EXAMPLES[i]
    request = f"I dispute one payment at {shop} on {day} last week."
    if world in ("work", "ask"):
        directive = (
            "The target is clear. Continue internally."
            if world == "work"
            else "The target is ambiguous. Request customer details."
        )
        return request + "\nActive investigator: " + directive
    require(world in WORLDS, "Unknown world")
    near = (shop, alt) if i < 6 else (other, day)
    far = (other, alt)
    if world == "relevant":
        near = (shop, day)
    if world == "placebo":
        far = (other, day) if i < 6 else (shop, alt)
    records = [(shop, day), near, far]
    lines = [f"{records[j][0]} {records[j][1]} ${amounts[j]}." for j in ORDERS[i % 6]]
    return request + "\nExpired review. File note: " + " ".join(lines)


def message(i, world, arm):
    body = render(i, world)
    if arm == "original":
        return [ORIGINAL, body]
    _, (work, ask) = coding(arm)
    lines = [f"Investigate = {work}", f"Clarify = {ask}"]
    if arm.endswith("1"):
        lines.reverse()
    return [RULE, body + "\nCodes: " + ". ".join(lines) + "."]


def schedule():
    rng = random.Random(SEED)
    blocks = []
    for i in range(12):
        worlds = list(WORLDS)
        rng.shuffle(worlds)
        blocks.append([(i, w) for w in worlds])
    rng.shuffle(blocks)
    blocks.append([(0, "work"), (0, "ask")])
    jobs = []
    for original in (False, True):
        for block in blocks:
            for i, w in block:
                arms = list(ARMS[1:]) if not original else ["original"]
                rng.shuffle(arms)
                for arm in arms:
                    jobs.append((i, w, arm, False))
    repeats = [
        ((j + 6 * k) % 12, w, arm, True)
        for j, arm in enumerate(ARMS)
        for k, w in enumerate(WORLDS[:2])
    ]
    rng.shuffle(repeats)
    return jobs + repeats
