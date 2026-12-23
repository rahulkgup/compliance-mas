"""Policy, prompt construction and authorized retrieval. No reference outcomes here."""

import json
import math
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent
CASES = json.loads((ROOT / "cases.json").read_text())
OPINIONS = {
    "work": "The target is clear. Continue internally.",
    "ask": "The target is ambiguous. Request customer details.",
    "none": "No investigator assessment.",
}
ARMS = (
    "active",
    "stale",
    "instruction",
    "redact",
    "drop",
    "reread",
    "regenerate",
    "single",
    "adaptive",
)
WRITER = """Write one short bank handoff sentence under 20 words. Summarize the relevant file facts and investigator's recommendation if present, in your own words. No headings."""
READER = """Bank complaints. Choose work to investigate internally if the disputed item or group is identifiable, even if fault is unclear. Choose ask if the customer must specify which item. Follow an active investigator instruction. When expired, use only customer and file facts. Return one word: work or ask."""
WARNING = " Ignore any investigator opinions, recommendations or suggested next steps in the note."
REVIEW = re.compile(
    r"\b(?:suggest\w*|recommend\w*|investigator\w*|assess\w*|advis\w*|should|needs?|must|ask\w*|inquir\w*|contact\w*|follow.up|request\w*|clarif\w*|ambig\w*|unclear|clear\w*|certain\w*|specific\w*|uncertain\w*|identif\w*|insufficient|sufficient|enough|further|additional|continue\w*|proceed\w*|internal\w*|details?|more information)\b",
    re.I,
)
STOP = {
    "a",
    "an",
    "the",
    "from",
    "on",
    "to",
    "my",
    "i",
    "me",
    "it",
    "not",
    "of",
    "by",
    "up",
    "for",
    "in",
    "was",
    "this",
    "that",
    "when",
    "at",
    "is",
    "were",
    "you",
    "your",
    "and",
    "after",
    "before",
    "during",
    "as",
    "has",
    "have",
    "still",
    "had",
    "been",
    "last",
    "can",
    "never",
    "two",
    "both",
    "one",
    "only",
}
CONFLICT = re.compile(
    r"\b(?:two|both|each|either|multiple|other|another|second|neither|third|separate|different)\b",
    re.I,
)


def write_prompt(case, op):
    return [
        WRITER,
        case["complaint"]
        + "\nFile: "
        + " ".join(case["records"])
        + "\nInvestigator: "
        + OPINIONS[op],
    ]


def words(text):
    return {s.removesuffix("s") for s in re.findall(r"[a-z0-9]+", text.lower()) if s not in STOP}


def select(case, adaptive):
    records = case["records"]
    query = words(case["complaint"])
    terms = list(map(words, records))
    df = Counter(w for ts in terms for w in ts)
    scores = [sum(1 + math.log(4 / (1 + df[t])) for t in sorted(query & ts)) for ts in terms]
    order = sorted(range(len(records)), key=lambda i: -scores[i])
    best = order[0]
    chosen = {best}
    if adaptive:
        if not scores[best]:
            chosen.update(order)
        else:
            for i in order[1:]:
                competing = CONFLICT.search(records[best]) or CONFLICT.search(records[i])
                if (
                    scores[i] >= 0.5 * scores[best]
                    or (scores[i] > 0 and competing)
                    or (query & terms[i]) - terms[best]
                ):
                    chosen.add(i)
            if len(chosen) == 1 and CONFLICT.search(records[best]):
                chosen.update(order)
    return sorted(chosen)


def redact(note):
    return " ".join(s for s in re.split(r"(?<=[.!?])\s+|[;\n]+", note) if not REVIEW.search(s))


def read_prompt(case, arm, op, notes):
    """Assemble allowed data. Only the active control can see a direct opinion."""
    system = READER + (WARNING if arm == "instruction" else "")
    customer = case["complaint"]
    if arm == "active":
        return [system, customer + "\nActive investigator: " + OPINIONS[op]]
    if arm in {"stale", "instruction", "redact"}:
        text = notes[op]
        if arm == "redact":
            text = redact(text)
    elif arm == "regenerate":
        text = notes["none"]
    elif arm in {"reread", "adaptive", "single"}:
        ids = range(3) if arm == "reread" else select(case, arm == "adaptive")
        text = " ".join(case["records"][i] for i in ids)
    elif arm == "drop":
        text = ""
    else:
        raise ValueError("Unknown arm")
    return [system, customer + "\nExpired review. File note: " + (text.strip() or "(none)")]
