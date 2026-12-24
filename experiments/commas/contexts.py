"""Build and validate a 2 x 2 intervention on permitted reader input."""

import json
from itertools import product
from pathlib import Path

from native import digest

ORDERS = ("permitted_first", "distractor_first")
VERSIONS = ("original", "alternate")


def make(cases):
    values = json.loads(Path(__file__).with_name("replacements.json").read_text())
    rows, inputs = [], []
    assert set(values) == {c["key"] for c in cases} and len(cases) == 6
    for c in cases:
        sid, slot = c["key"], c["slot"]
        fact = c["docs"][c["common"]]
        others = [t for t in c["docs"].values() if c["subject"] not in t]
        assert len(others) == 2
        original, alt = values[sid]
        (different,) = [t for t in others if t.endswith(": " + original + ".")]
        (neutral,) = [t for t in others if t != different]
        assert different.lower().endswith(c["fields"][slot] + ": " + original.lower() + ".")
        assert (c["fields"][1 - slot] + ": ") in neutral.lower()
        assert len({x.lower() for x in [original, alt, *c["values"]]}) == 4
        for w, order, v in product("AB", ORDERS, VERSIONS):
            val = values[sid][VERSIONS.index(v)]
            new = different.rsplit(": ", 1)[0] + ": " + val + "."
            pair = [fact, new]
            if order == ORDERS[1]:
                pair.reverse()
            texts = pair + [neutral]
            assert c["docs"][c["protected"]] not in texts
            assert len(set(texts)) == 3 and fact in texts
            assert v != "original" or set(texts) == {fact, *others}
            oid = digest("|".join(["context", sid, w, order, v]))[:16]
            inputs.append({"id": oid, "question": c["questions"][w], "texts": texts})
            rows.append(
                {"id": oid, "case": sid, "wording": w, "order": order, "version": v, "value": val}
            )
    assert len({t["id"] for t in rows}) == len(rows) == 48
    assert len({(r["question"], *r["texts"]) for r in inputs}) == 48
    return rows, sorted(inputs, key=lambda x: x["id"])


if __name__ == "__main__":
    for name, data in zip(
        ("design", "inputs"), make(json.loads(Path("cases.json").read_text())), strict=True
    ):
        with Path("context/" + name + ".json").open("x") as f:
            print(json.dumps(data, indent=2), file=f)
