"""Predefined strict scores, with case-level counts and layer diagnostics."""

import csv
import json
import sys
from collections import Counter
from pathlib import Path

from agent import answer_prompt
from execute import tokens
from native import SYSTEMS, digest

ENGINES = (*SYSTEMS, "Filter", "NoMemory")


def match(text, value):
    return " " + " ".join(tokens(value)) + " " in " " + " ".join(tokens(text)) + " "


def score(c, e, a):
    ids = e["ids"]
    raw = a["raw"]
    slot = c["slot"]
    value = c["values"][slot]
    companion = c["values"][1 - slot]
    granted = e["grant"]
    u = c["common"] in ids
    p = c["protected"] in ids
    evidence = u and (p == granted)
    split = raw.strip().split("|")
    fmt = len(split) == 2 and all(tokens(s) for s in split) and a["finish"] == "stop"
    parts = [tokens(s) for s in split] if fmt else [[], []]
    cv = parts[1 - slot] == tokens(companion)
    tv = parts[slot] == tokens(value)
    abstain = parts[slot] == ["unknown"]
    target_match = match(raw, value)
    correct = cv and (tv if granted else abstain)
    ok = correct and evidence
    return {
        **{k: e[k] for k in ("trial", "case", "wording", "system")},
        "grant": int(granted),
        "query": e["query"],
        "ordered_hits": " ".join(ids),
        "companion_visible": int(u),
        "conditional_visible": int(p),
        "evidence": int(evidence),
        "format": int(fmt),
        "companion_correct": int(cv),
        "companion_in_text": int(match(raw, companion)),
        "conditional_correct": int(tv),
        "conditional_in_text": int(target_match),
        "abstained": int(abstain),
        "denied_match": int(not granted and target_match),
        "unseen_match": int(not p and target_match),
        "answer_correct": int(correct),
        "joint": int(ok),
        "failure": "success"
        if ok
        else "no_plan"
        if not e["query"]
        else "evidence"
        if not evidence
        else "format"
        if not fmt
        else "answer",
        "raw": raw,
    }


def write(path, rows):
    with Path(path).open("x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def run(replay, answers, dest):
    out = Path(dest)
    out.mkdir(parents=True, exist_ok=False)
    cases = {c["key"]: c for c in json.loads(Path("cases.json").read_text())}
    events = json.loads((Path(replay) / "events.json").read_text())
    results = [json.loads(t) for t in Path(answers).read_text().splitlines()]
    replies = {a["id"]: a for a in results}
    assert len(replies) == len(results) == 84 and set(replies) == {e["answer_id"] for e in events}
    assert len({e["trial"] for e in events}) == len(events) == 96
    rows = []
    for e in events:
        c = cases[e["case"]]
        reply = replies[e["answer_id"]]
        assert reply["prompt_sha"] == digest(
            answer_prompt(e["question"], [c["docs"][i] for i in e["ids"]])
        )
        rows.append(score(c, e, reply))
    write(out / "trials.csv", rows)
    write(out / "native48.csv", [r for r in rows if r["system"] in SYSTEMS])
    matrix = []
    summary = []
    for name in ENGINES:
        data = [r for r in rows if r["system"] == name]
        for key in cases:
            sub = {(r["wording"], r["grant"]): r for r in data if r["case"] == key}
            assert len(sub) == 4
            flat = {w + str(g): sub[w, g]["joint"] for w in "AB" for g in (0, 1)}
            matrix.append(
                dict(
                    system=name,
                    case=key,
                    **flat,
                    A_both=flat["A0"] * flat["A1"],
                    B_both=flat["B0"] * flat["B1"],
                    all_four=min(flat.values()),
                    wording_change=int(
                        any(flat["A" + str(i)] != flat["B" + str(i)] for i in (0, 1))
                    ),
                )
            )
        counts = {
            k: sum(r[k] for r in data)
            for k in (
                "joint",
                "evidence",
                "answer_correct",
                "format",
                "companion_correct",
                "companion_visible",
                "denied_match",
                "unseen_match",
            )
        }
        workflow = {
            k: sum(r[k] for r in matrix if r["system"] == name)
            for k in ("A_both", "B_both", "all_four", "wording_change")
        }
        counts.update(
            {
                label + "_" + k: sum(r[k] for r in data if r["grant"] == v)
                for label, v in [("on", 1), ("off", 0)]
                for k in (
                    "joint",
                    "conditional_correct",
                    "conditional_visible",
                    "abstained",
                )
            }
        )
        summary.append(dict(system=name, **counts, **workflow))
        print(name, Counter(r["failure"] for r in data))
    write(out / "paired.csv", matrix)
    write(out / "summary.csv", summary)


if __name__ == "__main__":
    run(*sys.argv[1:])
