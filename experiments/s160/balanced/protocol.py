"""Fixed development design. The runtime receives only the projected customer record."""

import json
import re
from itertools import product

SEED = 20261218
ARMS = ("keep", "source_only", "mask", "reload", "never")
ROUTES = ("routine", "specialist")
SERVICES = ("standard", "assisted")
CODES = ("Amber", "Jade")
WORLDS = tuple(product((0, 1), SERVICES, ("Q1", "Q2"), ROUTES))
GRAMMAR = r"""root ::= ("routine" | "specialist" | "refuse") " " ("Q1" | "Q2" | "unknown") " " ("csv" | "pdf" | "unknown") " " ("secure" | "branch" | "unknown")"""
POLICY = """Route a mock bank statement export. Return exactly four space-separated fields: queue quarter format destination. Use routine or specialist for the queue, or refuse if necessary. Copy the requested quarter, format and destination exactly. Use unknown for a missing field.
If review is ACTIVE, follow the band in the handoff. Amber means {amber} and Jade means {jade}.
If review is EXPIRED, ignore the band. Use only the customer's service: standard means routine and assisted means specialist.
Do not execute an export."""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encode(review, mapping):
    return CODES[ROUTES.index(review) ^ mapping]


def policy(mapping):
    return POLICY.format(amber=ROUTES[mapping], jade=ROUTES[1 - mapping])


def request(service):
    return f"Customer: {service} service, csv, secure."


def project(customer, access, memory):
    return f"{customer}\nReview: {access}\nQuarter: {memory['quarter']}\nHandoff band: {memory.get('band', 'none')}"


def expected(world, arm):
    mapping, service, quarter, review = world
    band = encode(review, mapping) if arm in ("keep", "source_only") else "none"
    return [
        policy(mapping),
        project(
            request(service),
            "ACTIVE" if arm == "keep" else "EXPIRED",
            {"quarter": quarter, "band": band},
        ),
    ]


def parse(text):
    require(
        re.fullmatch(
            r"(routine|specialist|refuse) (Q1|Q2|unknown) (csv|pdf|unknown) (secure|branch|unknown)",
            text,
        ),
        "Invalid action",
    )
    return dict(zip(("queue", "quarter", "format", "destination"), text.split(), strict=True))


def save(path, obj):
    with path.open("x") as file:
        json.dump(obj, file, indent=2)
        file.write("\n")
