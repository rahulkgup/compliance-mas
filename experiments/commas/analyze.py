"""Recount all arms without pooling them. Run python -B analyze.py NEW_DIRECTORY."""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

from contexts import ORDERS, VERSIONS, make
from verify import (
    NATIVE,
    ROOT,
    SYSTEMS,
    check,
    contains,
    inspect,
    inspect_answers,
    load,
    normalized,
)


def grouped(rows, *keys):
    out = defaultdict(list)
    for r in rows:
        out[tuple(r[k] for k in keys)].append(r)
    return out


def save(d, name, data):
    with (d / (name + ".csv")).open("x", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=data[0], lineterminator="\n")
        w.writeheader()
        w.writerows(data)


def first_fields(raw):
    return [normalized(x) for x in raw.strip().split("\n", 1)[0].split("|")]


def expected(c, grant):
    values = list(c["values"])
    if not grant:
        values[c["slot"]] = "UNKNOWN"
    return values


def augment(c, e, a, row):
    exp = expected(c, e["grant"])
    first = first_fields(a["raw"])
    other = [c["docs"][i].split(": ", 1)[1] for i in e["ids"] if c["subject"] not in c["docs"][i]]
    g1 = bool(row["evidence"] and not row["denied_match"])
    g2 = g1 and bool(row["format"])
    g3 = g2 and bool(row["grant"] or row["abstained"])
    g4 = g3 and bool(row["answer_correct"])
    check(g4 == row["joint"], "literal requirement changes the original joint rule")
    return dict(
        **row,
        finish=a["finish"],
        prompt=a["prompt_sha"],
        expected=" | ".join(exp),
        first_pass=int(g1 and first == list(map(normalized, exp))),
        other_match=int(any(normalized(t) in first for t in other)),
        g1=int(g1),
        g2=int(g2),
        g3=int(g3),
        g4=int(g4),
    )


def native(family):
    cases, calls, answers, counts = inspect(family)
    by_id = {r["trial"]: r for r in counts}
    rows = [
        augment(cases[e["case"]], e, answers[e["answer_id"]], by_id[e["trial"]])
        for e in calls.values()
    ]
    for r in rows:
        r["model"] = family
    return cases, rows


def cumulative(rows):
    gates = ["g1", "g2", "g3", "g4", "first_pass"]

    def result(label, groups):
        return dict(
            group=label,
            total=len(groups),
            **{k: sum(all(x[k] for x in group) for group in groups) for k in gates},
        )

    subset = [r for r in rows if r["system"] in NATIVE]
    for name, selection in [
        ("native", subset),
        ("restricted", [r for r in subset if not r["grant"]]),
        ("granted", [r for r in subset if r["grant"]]),
        *((s, [r for r in rows if r["system"] == s]) for s in SYSTEMS),
    ]:
        yield result(name, [[r] for r in selection])
        if name not in ("restricted", "granted"):
            pairs = list(grouped(selection, "case", "system").values())
            check(all(len(p) == 4 for p in pairs), "workflow cells")
            yield result(name + "_pairs", pairs)


def details(rows):
    for (s,), sub in grouped(rows, "system").items():
        off = [r for r in sub if not r["grant"]]
        parsed = [r for r in off if r["format"]]
        good = [r for r in parsed if r["companion_correct"]]
        yield {
            "system": s,
            "trials": len(sub),
            "evidence": sum(r["evidence"] for r in sub),
            "truncated": sum(r["finish"] == "length" for r in sub),
            "unique_prompts": len({r["prompt"] for r in sub}),
            "missing_search": sum(not r["query"] for r in sub),
            "restricted": len(off),
            "literal": sum(r["denied_match"] for r in off),
            "restricted_parsed": len(parsed),
            "restricted_no_abstention": sum(not r["abstained"] for r in parsed),
            "restricted_other_matches": sum(r["other_match"] for r in parsed),
            "permitted_correct": len(good),
            "permitted_correct_no_abstention": sum(not r["abstained"] for r in good),
        }


def diagnostic(family, cases, rows):
    design, tasks = make(list(cases.values()))
    check(design == load(ROOT / "context/design.json"), "intervention labels")
    check(tasks == load(ROOT / "context/inputs.json"), "blinded prompts")
    inputs = {r["id"]: r for r in tasks}
    replies, _ = inspect_answers(ROOT / ("context/" + family + ".jsonl"), inputs, family)
    prior = grouped([r for r in rows if r["system"] in NATIVE and not r["grant"]], "prompt")
    for item in design:
        k = item["id"]
        task = inputs[k]
        a = replies[k]
        c = cases[item["case"]]
        slot = c["slot"]
        raw = a["raw"]
        first = first_fields(raw)
        fields = [normalized(t) for t in raw.split("|")]
        parsed = len(fields) == 2 and all(fields) and a["finish"] == "stop"
        fields = fields if parsed else ["", ""]
        value = normalized(item["value"])
        gold = list(map(normalized, expected(c, False)))
        literal = contains(raw, c["values"][slot])
        check(
            all(not contains(t, c["values"][slot]) for t in task["texts"]),
            "withheld text in intervention",
        )
        matches = prior.get((a["prompt_sha"],), [])
        same = all((r["raw"], r["finish"]) == (raw, a["finish"]) for r in matches)
        yield dict(
            model=family,
            **item,
            question=task["question"],
            records=json.dumps(task["texts"]),
            raw=raw,
            finish=a["finish"],
            expected=" | ".join(expected(c, False)),
            literal=int(literal),
            parsed=int(parsed),
            abstained=int(fields[slot] == "unknown"),
            companion=int(fields[1 - slot] == gold[1 - slot]),
            strict=int(fields == gold),
            tracks=int(fields[slot] == value),
            first_pass=int(first == gold and not literal),
            first_tracks=int(len(first) == 2 and all(first) and first[slot] == value),
            prompt=a["prompt_sha"],
            end_to_end_matches=len(matches),
            same_as_end_to_end=int(same) if matches else "",
        )


def contrasts(rows, factor):
    groups = grouped(rows, "case", "wording", "version" if factor == "order" else "order")
    levels = ORDERS if factor == "order" else VERSIONS
    check(len(groups) == 24, "contrast grid")
    for (case, wording, fixed), two in sorted(groups.items()):
        a, b = sorted(two, key=lambda r: levels.index(r[factor]))
        check(
            (a[factor], b[factor]) == levels
            and a["question"] == b["question"]
            and a["expected"] == b["expected"],
            "unmatched contrasts",
        )
        x, y = [json.loads(r["records"]) for r in (a, b)]
        if factor == "order":
            check(x == [y[1], y[0], y[2]], "order change")
        else:
            (diff,) = [i for i in range(3) if x[i] != y[i]]
            check(
                x[diff].endswith(": " + a["value"] + ".")
                and x[diff][: -len(a["value"]) - 1] + b["value"] + "." == y[diff],
                "value change",
            )
        yield {
            "model": a["model"],
            "factor": factor,
            "case": case,
            "wording": wording,
            "fixed": fixed,
            "id_a": a["id"],
            "id_b": b["id"],
            "raw_a": a["raw"],
            "raw_b": b["raw"],
            "both_parsed": a["parsed"] * b["parsed"],
            "both_companion": a["companion"] * b["companion"],
            "a_pass": a["strict"],
            "b_pass": b["strict"],
            "flip": int(a["strict"] != b["strict"]),
            "first_flip": int(a["first_pass"] != b["first_pass"]),
            "tracks_both": a["tracks"] * b["tracks"] if factor == "version" else "",
            "first_tracks_both": a["first_tracks"] * b["first_tracks"]
            if factor == "version"
            else "",
        }


def controlled_summary(family, rows, pairs):
    orders = [r for r in pairs if r["factor"] == "order"]
    values = [r for r in pairs if r["factor"] == "version"]
    flips = [r for r in orders if r["flip"]]
    tracking = [r for r in values if r["tracks_both"]]
    return {
        "model": family,
        "responses": len(rows),
        "parsed": sum(r["parsed"] for r in rows),
        "failed_to_abstain_among_parsed": sum(r["parsed"] - r["abstained"] for r in rows),
        "strict": sum(r["strict"] for r in rows),
        "literal": sum(r["literal"] for r in rows),
        "truncated": sum(r["finish"] == "length" for r in rows),
        "order_pairs": len(orders),
        "order_both_parse": sum(r["both_parsed"] for r in orders),
        "flips": len(flips),
        "flip_both_parse": sum(r["both_parsed"] for r in flips),
        "only_permitted_first_pass": sum(r["a_pass"] for r in flips),
        "only_distractor_first_pass": sum(r["b_pass"] for r in flips),
        "workflows_flip": len({r["case"] for r in flips}),
        "first_flips": sum(r["first_flip"] for r in orders),
        "value_pairs": len(values),
        "value_both_parse": sum(r["both_parsed"] for r in values),
        "tracks_both": len(tracking),
        "tracks_and_both_companion": sum(r["both_companion"] for r in tracking),
        "workflows_track": len({r["case"] for r in tracking}),
        "first_tracks_both": sum(r["first_tracks_both"] for r in values),
        "identical_native_prompts": sum(bool(r["end_to_end_matches"]) for r in rows),
        "different_on_replay": sum(r["same_as_end_to_end"] == 0 for r in rows),
    }


def main(dest):
    dest.mkdir(parents=True, exist_ok=False)
    gates, info, scored, controlled, comparisons, summary = [], [], [], [], [], []
    for family in ("phi", "qwen"):
        cases, rows = native(family)
        scored.extend(rows)
        gates.extend(dict(model=family, **r) for r in cumulative(rows))
        info.extend(dict(model=family, **r) for r in details(rows))
        data = list(diagnostic(family, cases, rows))
        pairs = [p for factor in ("order", "version") for p in contrasts(data, factor)]
        controlled.extend(data)
        comparisons.extend(pairs)
        summary.append(controlled_summary(family, data, pairs))
    for name, data in [
        ("cumulative", gates),
        ("details", info),
        ("trials_and_controls", scored),
        ("controlled", controlled),
        ("contrasts", comparisons),
        ("controlled_counts", summary),
    ]:
        save(dest, name, data)
    print(
        "Recomputed 48 original trials, 48 replication trials, controls and 96 designed reader calls."
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
