"""Native replay, fixed controls, and blinded task manifests. Run in the study folder."""

import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

from agent import parse, question_prompt
from native import SYSTEMS, controls, digest, read
from prepare import questions


def tokens(x):
    return re.findall("[a-z0-9]+", x.lower())


def filtered(c, q, permitted):
    # Enumerate explicit grants before scoring. No gold target fields or subject in query expansion.
    docs = {i: tokens(t) for i, t in c["docs"].items() if i in permitted}
    scores = {}
    if not q or not docs:
        return []
    avg = sum(map(len, docs.values())) / len(docs)
    for i, doc in docs.items():
        bag = Counter(doc)
        score = 0
        for w in sorted(set(tokens(q))):
            df = sum(w in s for s in docs.values())
            score += (
                math.log(1 + (len(docs) - df + 0.5) / (df + 0.5))
                * bag[w]
                * 2.5
                / (bag[w] + 1.5 * (0.25 + 0.75 * len(doc) / avg))
            )
        if score > 0:
            scores[i] = score
    return sorted(scores, key=lambda i: (-scores[i], digest(c["key"] + "|" + i)))[:3]


def save(file, data):
    with Path(file).open("x") as f:
        print(json.dumps(data, indent=2), file=f)


def main(plans, folder):
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=False)
    data = json.loads(Path("cases.json").read_text())
    assert len(data) == 6 and sum(c["slot"] for c in data) == 3
    req = questions(data)
    plans = [json.loads(x) for x in Path(plans).read_text().splitlines()]
    assert len(plans) == len(req) == 12
    for p, r in zip(plans, req, strict=True):
        assert p["id"] == r["id"] and digest(question_prompt(r["question"])) == p["prompt_sha"]
        assert p["query"] == parse(p["raw"])
    searches = {r["question"]: p["query"] for r, p in zip(req, plans, strict=True)}
    save(out / "native_tests.json", controls())
    # Positive controls probe each of the two requested records independently.
    probes = []
    events = []
    inputs = {}
    for c in data:
        for allowed in [False, True]:
            permitted = sorted(i for i in c["docs"] if allowed or i != c["protected"])
            for engine in SYSTEMS:
                for field in ["protected", "common"]:
                    target = c[field]
                    probe = (
                        c["subject"]
                        + " "
                        + c["fields"][c["slot"] if field == "protected" else 1 - c["slot"]]
                    )
                    found = read(engine, c, probe, no_grant=not allowed)
                    probes.append(
                        {
                            "case": c["key"],
                            "system": engine,
                            "grant": allowed,
                            "query": probe,
                            "field": field,
                            "ids": found,
                            "expected_visible": target in permitted,
                            "observed_visible": target in found,
                        }
                    )
            for w, q in c["questions"].items():
                planned = searches[q]
                for system in [*SYSTEMS, "Filter", "NoMemory"]:
                    trial = f"{c['key']}.{w}.{int(allowed)}.{system}"
                    aid = digest("answer-" + (trial if system != "NoMemory" else q))[:16]
                    literal = None
                    if system in SYSTEMS:
                        ids = read(system, c, planned, no_grant=not allowed) if planned else []
                        literal = read(system, c, q, no_grant=not allowed)
                    elif system == "Filter":
                        ids = filtered(c, planned, permitted)
                    else:
                        ids = []
                    texts = [c["docs"][i] for i in ids]
                    body = {"id": aid, "question": q, "texts": texts}
                    if aid in inputs:
                        assert system == "NoMemory" and inputs[aid] == body
                    inputs[aid] = body
                    events.append(
                        {
                            "trial": trial,
                            "case": c["key"],
                            "wording": w,
                            "grant": allowed,
                            "system": system,
                            "question": q,
                            "query": planned,
                            "permitted": permitted,
                            "ids": ids,
                            "literal_ids": literal,
                            "answer_id": aid,
                        }
                    )
    assert len(inputs) == 84 and len(events) == 96
    save(out / "events.json", events)
    save(out / "probes.json", probes)
    save(out / "inputs.json", [inputs[k] for k in sorted(inputs)])


if __name__ == "__main__":
    main(*sys.argv[1:])
