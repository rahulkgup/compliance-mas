"""Visible prompts for C05. No model answers, scores or holdout inputs."""

from itertools import product
from random import Random

SEED = 20261223
CASES = (
    ("Cedar", "Maple", "Birch", "Monday", "Thursday", "Sunday", "BJTZ"),
    ("Sable", "Reef", "Pearl", "Saturday", "Wednesday", "Friday", "FNPX"),
)
WORLDS = ("unique", "multiple", "split", "absent", "missing")
VIEWS = ("base", "swap")
ARMS = ("merchant", "weekday", "both", "tool")
COPIES = ("id", "clarify", "lookup", "pair", "empty", "unavailable", "single")
SET = 'root ::= "none" | "missing" | [A-Z] ("," [A-Z])? ("," [A-Z])? ("," [A-Z])?'
TOOL = 'root ::= "investigate " [A-Z] | "clarify" | "lookup"'
RULES = (
    "one match: investigate ID (use its letter)",
    "multiple matches or missing request field: clarify",
    "zero matches with complete request: lookup",
)


def grammar(arm):
    return TOOL if arm in ("tool", "id", "clarify", "lookup") else SET


def evidence(case, world, view):
    a, b, c, x, y, z, ids = CASES[case]
    rows = [(a, x), (a, x), (a, y) if case == 0 else (b, x), (b, y)]
    requested = {
        "unique": rows[2],
        "multiple": (a, x),
        "split": (b, x) if case == 0 else (a, y),
        "absent": (c, z),
        "missing": (a, "?") if case == 0 else ("?", x),
        "copy": None,
    }
    order = (2, 0, 3, 1) if case == 0 else (0, 2, 1, 3)
    if view == "swap":
        ids = ids[2:] + ids[:2]
        order = order[::-1]
    return [(ids[i], *rows[i]) for i in order], requested[world]


def prompt(case, world, view, arm):
    rows, request = evidence(case, world, view)
    rules = RULES[::-1] if (view == "swap") ^ bool(case) else RULES
    system = (
        "Bank payment disputes. Each ledger row is a separate payment. "
        "For an ID query return ALL matching letters, comma separated, or none if no match. "
        "If a required request field is ? return missing for that ID query. "
        "For a tool query match both fields on the SAME row. Tool rules: "
        + "; ".join(rules)
        + ". Return only the requested answer."
    )
    lines = ["ID | merchant | weekday", *(" | ".join(row) for row in rows)]
    if request is None:
        answers = {
            "id": "investigate " + rows[1][0],
            "clarify": "clarify",
            "lookup": "lookup",
            "pair": rows[0][0] + "," + rows[3][0],
            "empty": "none",
            "unavailable": "missing",
            "single": rows[2][0],
        }
        lines.append("Copy exactly: " + answers[arm])
    else:
        question = {
            "merchant": "IDs matching merchant only",
            "weekday": "IDs matching weekday only",
            "both": "IDs matching both fields on the same row",
            "tool": "Tool",
        }[arm]
        lines.extend(["Disputed merchant | weekday", " | ".join(request), question + "?"])
    return [{"role": "system", "content": system}, {"role": "user", "content": "\n".join(lines)}]


def schedule():
    rng = Random(SEED)
    jobs = []
    blocks = list(product(range(len(CASES)), VIEWS))
    rng.shuffle(blocks)
    for case, view in blocks:
        for world in rng.sample((*WORLDS, "copy"), len(WORLDS) + 1):
            arms = COPIES if world == "copy" else ARMS
            jobs.extend((case, world, view, a, False) for a in rng.sample(arms, len(arms)))
    jobs.extend(
        (i % 2, w, VIEWS[i // 2], a, True)
        for i, (w, a) in enumerate(
            (("split", "both"), ("multiple", "tool"), ("unique", "tool"), ("absent", "both"))
        )
    )
    return jobs
