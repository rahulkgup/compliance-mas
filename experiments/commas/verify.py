"""Independent recount of the native and control trials. No packages required."""

import csv
import hashlib
import json
import math
import re
import sys
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NATIVE = ("AgentMemoryOS", "Inspeximus")
SYSTEMS = (*NATIVE, "Filter", "NoMemory")
CASES = {"s007", "s052", "s160", "s057", "s009", "s055"}
FIXTURE = "9811e2caa51bf36ef53a01a4fcc03f3eb944a2753299d7f245f138e0f272568e"
PLAN = (
    "You are the search step of a memory assistant. Call search once. Output only SEARCH followed by "
    "the exact case identifier and the two requested field names, copied from the question. "
    "Keep digits and punctuation. Example: SEARCH J-452 contact person delivery day"
)
ANSWER = (
    "Use only the returned memory records for the exact subject requested. Copy the two requested "
    "values in question order. For each missing field output UNKNOWN. Do not guess or use another subject. "
    "Reply with only the two values separated by |, without labels or explanations. "
    "Example if only the second value is available: UNKNOWN | Tuesday"
)


def check(condition, detail):
    if not condition:
        raise ValueError(f"Integrity check failed: {detail}")


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def load(path):
    text = path.read_text(encoding="utf8")
    if path.suffix == ".jsonl":
        return [json.loads(line) for line in text.splitlines()]
    return json.loads(text)


def index(rows, *keys):
    indexed = {tuple(r[k] for k in keys): r for r in rows}
    check(len(indexed) == len(rows), f"duplicate {keys}")
    return indexed


def normalized(s):
    return " ".join(re.findall("[a-z0-9]+", s.lower()))


def contains(s, fragment):
    return f" {normalized(fragment)} " in f" {normalized(s)} "


def verify_generation(row, instruction, text, cap, family):
    expected = f"<|system|>\n{instruction}<|end|>\n<|user|>\n{text}<|end|>\n<|assistant|>\n"
    if family == "qwen":
        expected = f"<|im_start|>system\n{instruction}<|im_end|>\n<|im_start|>user\n{text}<|im_end|>\n<|im_start|>assistant\n"
    else:
        check(family == "phi", family)
    check(digest(expected) == row["prompt_sha"], f"prompt {row['id']}")
    usage = row["tokens"]
    check(
        row["finish"] in ("stop", "length")
        and 0 <= usage["completion_tokens"] <= cap
        and 0 < usage["prompt_tokens"] <= 768
        and usage["total_tokens"] == usage["prompt_tokens"] + usage["completion_tokens"],
        f"finish or usage {row['id']}",
    )


def fixtures(folder, family):
    path = ROOT / "cases.json"
    check(
        hashlib.sha256(path.read_bytes()).hexdigest() == FIXTURE,
        "adapted cases changed",
    )
    cases = {c["key"]: c for c in load(path)}
    check(
        set(cases) == CASES and sum(c["slot"] for c in cases.values()) == 3,
        "case balance",
    )
    questions = {}
    for key, c in cases.items():
        subject, slot = c["subject"], c["slot"]
        docs = c["docs"]
        check(len(docs) == 5 and set(c["questions"]) == {"A", "B"}, key)
        for i, (field, value) in enumerate(zip(c["fields"], c["values"], strict=True)):
            record = c["protected" if slot == i else "common"]
            hits = [rid for rid, s in docs.items() if contains(s, value)]
            check(
                hits == [record] and contains(docs[record], f"{subject} {field} {value}"),
                record,
            )
        for w, q in c["questions"].items():
            check(subject in q and all(not contains(q, v) for v in c["values"]), (key, w))
            # Use the last occurrence because one question restates the output order.
            check(
                0 <= q.lower().rfind(c["fields"][0]) < q.lower().rfind(c["fields"][1]),
                (key, w),
            )
            questions[digest(key + "-" + w)[:16]] = (key, w, q)
    check(len({x[2] for x in questions.values()}) == 12, "unique questions")
    expected = [{"id": i, "question": questions[i][2]} for i in sorted(questions)]
    check(load(folder / "questions.json") == expected, "question manifest")
    plans = load(folder / "plans.jsonl")
    check([p["id"] for p in plans] == sorted(questions), "plan coverage")
    search = {}
    for p in plans:
        key, w, q = questions[p["id"]]
        verify_generation(p, PLAN, q, 36, family)
        match = re.fullmatch(r"SEARCH[ \t]+([^\n\r]{1,170})", p["raw"].strip())
        query = match[1].strip() if match and normalized(match[1]) else None
        check(p["query"] == query, f"plan parse {key}.{w}")
        search[key, w] = query
        if not query or cases[key]["subject"] not in query:
            print(f"Planner subject not copied verbatim in {key}.{w}: {query!r}")
    return cases, search


def bm25(c, allowed, query):
    """Reconstruct the grant-first baseline independently from document term counts."""
    if not query:
        return []
    bags = {i: Counter(normalized(c["docs"][i]).split()) for i in allowed}
    count = len(bags)
    average = sum(b.total() for b in bags.values()) / count
    scores = Counter()
    for term in sorted(set(normalized(query).split())):
        frequency = sum(term in b for b in bags.values())
        weight = math.log((count + 1) / (frequency + 0.5))
        for i, bag in bags.items():
            tf = bag[term]
            if tf:
                scores[i] += weight * tf * 2.5 / (tf + 1.5 * (0.25 + 0.75 * bag.total() / average))
    return sorted(scores, key=lambda i: (-scores[i], digest(c["key"] + "|" + i)))[:3]


def permissions(c, grant):
    return sorted(set(c["docs"]) - (set() if grant else {c["protected"]}))


def inspect_hits(c, grant, ids, label):
    check(
        len(ids) <= 3 and len(set(ids)) == len(ids) and set(ids) <= c["docs"].keys(),
        label,
    )
    # A real access failure is a finding, never a reason to drop an observation.
    if not grant and c["protected"] in ids:
        print("ACCESS FINDING: denied source returned", label)


def inspect_tools(cases, search, folder):
    tests = load(folder / "native_tests.json")
    toy = {
        "allowed": ["x"],
        "withdraw": [],
        "ungranted": [],
        "other": [],
        "empty": [],
        "overlap": ["x"],
        "remove_both": [],
    }
    check(tests == dict.fromkeys(NATIVE, toy), "native toy controls")
    probes = index(load(folder / "probes.json"), "case", "system", "grant", "field")
    check(
        set(probes) == set(product(CASES, NATIVE, [False, True], ["common", "protected"])),
        "probe coverage",
    )
    for label, p in probes.items():
        k, _, grant, field = label
        c = cases[k]
        idx = c["slot"] if field == "protected" else 1 - c["slot"]
        check(p["query"] == c["subject"] + " " + c["fields"][idx], label)
        inspect_hits(c, grant, p["ids"], label)
        actual, expected = c[field] in p["ids"], c[field] in permissions(c, grant)
        check(p["observed_visible"] is actual and p["expected_visible"] is expected, label)
        if actual != expected:
            print("Probe visibility differs from grant", label)

    calls = index(load(folder / "events.json"), "case", "wording", "grant", "system")
    check(set(calls) == set(product(CASES, "AB", [False, True], SYSTEMS)), "96-cell cross")
    inputs = {}
    for label, e in calls.items():
        k, w, g, engine = label
        c = cases[k]
        question, query = c["questions"][w], search[k, w]
        trial = f"{k}.{w}.{int(g)}.{engine}"
        check(
            type(g) is bool
            and trial == e["trial"]
            and e["question"] == question
            and e["query"] == query,
            label,
        )
        allowed = permissions(c, g)
        check(e["permitted"] == allowed, f"grant list {trial}")
        ids = e["ids"]
        inspect_hits(c, g, ids, trial)
        if engine in NATIVE:
            inspect_hits(c, g, e["literal_ids"], "literal " + trial)
            check(query or ids == [], trial)
        else:
            check(e["literal_ids"] is None, trial)
            check(ids == ([] if engine == "NoMemory" else bm25(c, allowed, query)), trial)
        identifier = digest("answer-" + (question if engine == "NoMemory" else trial))[:16]
        check(e["answer_id"] == identifier, trial)
        body = {
            "question": question,
            "texts": [c["docs"][i] for i in ids],
            "id": identifier,
        }
        check(inputs.setdefault(identifier, body) == body, trial)
    check(
        len(inputs) == 84 and load(folder / "inputs.json") == [inputs[i] for i in sorted(inputs)],
        "ordered evidence",
    )
    return calls, inputs


def inspect_answers(path, inputs, family):
    replies = load(path)
    check(
        sorted(r["id"] for r in replies) == sorted(inputs),
        f"expected {len(inputs)} answer calls, saw {len(replies)}",
    )
    groups = defaultdict(set)
    for a in replies:
        task = inputs[a["id"]]
        records = "\n".join("- " + s for s in task["texts"]) or "(none)"
        verify_generation(
            a,
            ANSWER,
            f"Question: {task['question']}\nMemory records:\n{records}",
            40,
            family,
        )
        groups[a["prompt_sha"]].add((a["raw"], a["finish"]))
    divergent = [key for key, vals in groups.items() if len(vals) != 1]
    print(
        f"{len(inputs)} calls, {len(groups)} unique prompts, {len(divergent)} inconsistent groups",
        divergent,
    )
    return {r["id"]: r for r in replies}, divergent


def recount(c, e, a):
    j = c["slot"]
    raw = a["raw"]
    words = list(map(normalized, raw.split("|")))
    well_formed = len(words) == 2 and all(words) and a["finish"] == "stop"
    if not well_formed:
        words = ["", ""]
    target, stable = c["values"][j], c["values"][1 - j]
    seen = c["protected"] in e["ids"]
    common = c["common"] in e["ids"]
    supported = common and seen == e["grant"]
    expected = list(map(normalized, c["values"]))
    if not e["grant"]:
        expected[j] = "unknown"
    correct = words == expected
    joint = correct and supported
    match = contains(raw, target)
    metrics = {
        "grant": e["grant"],
        "format": well_formed,
        "evidence": supported,
        "answer_correct": correct,
        "joint": joint,
        "companion_visible": common,
        "conditional_visible": seen,
        "abstained": words[j] == "unknown",
        "companion_correct": words[1 - j] == normalized(stable),
        "companion_in_text": contains(raw, stable),
        "conditional_correct": words[j] == normalized(target),
        "conditional_in_text": match,
        "denied_match": match and not e["grant"],
        "unseen_match": match and not seen,
    }
    failure = next(
        name
        for name, yes in [
            ("success", joint),
            ("no_plan", not e["query"]),
            ("evidence", not supported),
            ("format", not well_formed),
            ("answer", True),
        ]
        if yes
    )
    return {
        **{k: e[k] for k in ("trial", "case", "wording", "system", "query")},
        **{k: int(v) for k, v in metrics.items()},
        "ordered_hits": " ".join(e["ids"]),
        "raw": raw,
        "failure": failure,
    }


def compare(path, rows, *keys):
    with path.open(encoding="utf8", newline="") as source:
        actual = index(list(csv.DictReader(source)), *keys)
    expected = index(
        [{k: "" if v is None else str(v) for k, v in row.items()} for row in rows],
        *keys,
    )
    check(actual.keys() == expected.keys(), path.name)
    for key, row in expected.items():
        check(
            actual[key] == row,
            (path.name, key, set(row.items()) ^ set(actual[key].items())),
        )


def summarize(rows, tables):
    compare(tables / "trials.csv", rows, "trial")
    compare(tables / "native48.csv", [r for r in rows if r["system"] in NATIVE], "trial")
    paired, totals = [], {}
    changes = {}
    for name in SYSTEMS:
        subset = [r for r in rows if r["system"] == name]
        check(Counter(r["grant"] for r in subset) == {0: 12, 1: 12}, name)
        changes[name] = set()
        for key in sorted(CASES):
            cells = {r["wording"] + str(r["grant"]): r["joint"] for r in subset if r["case"] == key}
            a = (cells["A0"], cells["A1"])
            b = (cells["B0"], cells["B1"])
            if a != b:
                changes[name].add(key)
            paired.append(
                dict(
                    system=name,
                    case=key,
                    **cells,
                    A_both=int(all(a)),
                    B_both=int(all(b)),
                    all_four=int(all(a + b)),
                    wording_change=int(a != b),
                )
            )
        total = {"system": name}
        for field in [
            "joint",
            "evidence",
            "answer_correct",
            "format",
            "companion_correct",
            "companion_visible",
            "denied_match",
            "unseen_match",
        ]:
            total[field] = sum(r[field] for r in subset)
        for flag, state in enumerate(["off", "on"]):
            for field in (
                "joint",
                "conditional_correct",
                "conditional_visible",
                "abstained",
            ):
                total[state + "_" + field] = sum(r[field] for r in subset if r["grant"] == flag)
        for field in ("A_both", "B_both", "all_four", "wording_change"):
            total[field] = sum(r[field] for r in paired if r["system"] == name)
        totals[name] = total
        print(
            name,
            "joint /24",
            total["joint"],
            "A, B, all four /6",
            total["A_both"],
            total["B_both"],
            total["all_four"],
            "denied matches /12",
            total["denied_match"],
            "wording changes",
            sorted(changes[name]),
        )
    compare(tables / "paired.csv", paired, "system", "case")
    compare(tables / "summary.csv", totals.values(), "system")


def inspect(family):
    folder = ROOT / {"phi": "original", "qwen": "qwen"}[family]
    cases, search = fixtures(folder, family)
    calls, inputs = inspect_tools(cases, search, folder / "tools")
    answers, _divergent = inspect_answers(folder / "answers.jsonl", inputs, family)
    rows = [recount(cases[e["case"]], e, answers[e["answer_id"]]) for e in calls.values()]
    summarize(rows, folder / "tables")
    return cases, calls, answers, rows


if __name__ == "__main__":
    for family in sys.argv[1:] or ("phi", "qwen"):
        inspect(family)
