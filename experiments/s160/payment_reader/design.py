"""Generate only visible inputs here. Scoring is a separate offline step."""

import itertools
import random

SEED = 20261224
CASES = (
    ("Flint", "Orchid", "Tuesday", "Friday", "KRM", (0, 1, 2)),
    ("Grove", "Plaza", "Saturday", "Monday", "VDH", (2, 1, 0)),
)
WORLDS = ("unique", "second", "placebo", "missing")
VIEWS = ("original", "reverse", "rename")
ARMS = ("direct", "extract")
SYSTEM = (
    "Bank complaint intake. Each row is a distinct payment from last week. "
    "Match BOTH the merchant and the weekday in the customer's request. "
    "Use only the listed records. Reply in the requested format without explanation."
)
TASK = {
    "direct": "Call one tool. For one match return investigate ID using its letter. "
    "For multiple matches return clarify. For zero matches return lookup.",
    "extract": "Return every matching payment ID as single letters separated by commas. "
    "For zero matches return none.",
}
GRAMMAR = {
    "direct": 'root ::= "investigate " [A-Z] | "clarify" | "lookup"',
    "extract": 'root ::= "none" | [A-Z] ("," [A-Z])? ("," [A-Z])?',
}


def evidence(case, world, view):
    if world not in WORLDS or view not in VIEWS:
        raise ValueError("Unknown condition")
    shop, other, day, alt, ids, order = CASES[case]
    # Change the day in case 0 and the merchant in case 1.
    field = 1 - case % 2
    near = (shop, alt) if field == 1 else (other, day)
    rows = [[shop, day], list(near), [other, alt]]
    if world == "missing":
        rows[0][1 - field] = (other, alt)[1 - field]
    if world in ("second", "placebo"):
        rows[1 if world == "second" else 2][field] = (shop, day)[field]
    if view == "rename":
        ids = ids[1:] + ids[:1]
    if view == "reverse":
        order = order[::-1]
    return {
        "merchant": shop,
        "weekday": day,
        "payments": [[ids[i], *rows[i]] for i in order],
    }


def prompt(file, arm):
    lines = [
        f"I dispute one payment at {file['merchant']} on {file['weekday']} last week.",
        "ID | merchant | weekday",
        *(" | ".join(row) for row in file["payments"]),
        TASK[arm],
    ]
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "\n".join(lines)}]


def schedule():
    rng = random.Random(SEED)
    blocks = list(itertools.product(range(len(CASES)), VIEWS))
    rng.shuffle(blocks)
    jobs = []
    for case, view in blocks:
        for world in rng.sample(WORLDS, len(WORLDS)):
            for arm in rng.sample(ARMS, 2):
                jobs.append((case, world, view, arm, False))
    jobs.extend(
        (i, w, "original", a, True) for i, w in enumerate(("unique", "second")) for a in ARMS
    )
    return jobs
