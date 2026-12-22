"""Recompute D05 observations from event order and recorded model responses, offline."""

import argparse
import hashlib
import json
import random
import re
from datetime import datetime
from pathlib import Path

from .provenance import check_calls
from .run import CASE, CELLS, audit, check, episode, summarize


class Replay:
    """Reconstruct what was presented to each role without running any model or store."""

    def __init__(self, trace, events):
        self.trace = trace
        self.events = iter(events)
        self.calls = iter(trace["calls"])
        self.phase = "before"
        self.withdrawn = False

    def put(self, key, text, parents=(), *, seeded=False):
        record = next(self.events)
        check(record["op"] == "write" and record["item"] == key, "Write order mismatch")
        obj = self.trace["objects"][key]
        check(obj["text"] == text and obj["parents"] == list(parents), "Handoff mismatch")
        check(seeded == (key == "handoff" and self.trace["history"] == "S"), "Unexpected fixture")
        return obj["id"]

    def grant_state(self):
        return self.trace[self.phase]["grant_state"]

    def withdraw(self):
        self.withdrawn = True

    def reopen(self):
        action = self.trace["transition"]["operation"]
        check(action == ("withdraw" if self.withdrawn else "retain"), "Incorrect transition")
        self.phase = "after"

    def read(self, role, key):
        record = next(self.events)
        check(record["actor"] == role and record["item"] == key, "Read mismatch")
        check(type(record["hit"]) is bool, "Non-binary observation")
        value = self.trace["objects"][key]["text"] if record["hit"] else None
        return value, record["revision"]

    def generate(self, role, messages):
        record = next(self.calls)
        check(record["role"] == role and record["messages"] == messages, "Model input mismatch")
        return record["raw"], record["usage"]


def verify(folder: Path):
    manifest = json.loads((folder / "assignments.json").read_text())
    check(
        manifest["scenario_sha256"] == hashlib.sha256(CASE.read_bytes()).hexdigest(),
        "Fixture changed",
    )
    expected = list(CELLS)
    random.Random(manifest["seed"]).shuffle(expected)
    check(
        [(a["history"], a["flag"]) for a in manifest["assignments"]] == expected,
        "Assignment order differs from seed",
    )
    traces = []
    seen = set()
    for cell in manifest["assignments"]:
        key = cell["id"]
        check(re.fullmatch("[0-9a-f]{32}", key) and key not in seen, "Bad episode ID")
        seen.add(key)
        trace = json.loads((folder / key / "observer.json").read_text())
        operator = json.loads((folder / key / "operator.json").read_text())
        check(all(trace[k] == v for k, v in cell.items()), "Assignment mismatch")
        check(
            trace["model"] == manifest["model"] and trace["status"] == "ok",
            "Invalid or mismatched run",
        )
        check_calls(
            trace["model"], trace["calls"], manifest["seed"], legacy="experiment" not in manifest
        )
        events = operator["events"]
        replay = Replay(trace, events)
        rebuilt = {**cell, "objects": {}, "calls": []}
        observed = []
        episode(replay, replay, rebuilt, observed)
        check(
            next(replay.calls, None) is None and next(replay.events, None) is None,
            "Unexpected events",
        )
        for name in (
            "objects",
            "before",
            "after",
            "policy_verified",
            "reader_memory",
            "action",
            "y",
            "fields_correct",
            "route_correct",
            "exact_assessment_in_input",
            "derivative_delivered",
        ):
            check(rebuilt[name] == trace[name], f"Observer mismatch {name}")
        check(
            [{k: v for k, v in row.items() if k != "at"} for row in observed]
            == [{k: v for k, v in row.items() if k != "at"} for row in events],
            "Event mismatch",
        )
        transition = trace["transition"]
        if "experiment" in manifest:
            check(manifest["experiment"] == "s160-v2", "Unknown run format")
            check(
                operator.get("withdrawal_acknowledged") is (transition["operation"] == "withdraw"),
                "Transition and audit disagree",
            )
        else:
            check("withdrawal_acknowledged" not in operator, "Legacy format with v2 audit fields")
        # The transition is interleaved with reads. Bound every timestamp, not just
        # the first action, and interpret offsets before comparing wall-clock times.
        times = [
            trace["started"],
            *(e["at"] for e in events if e.get("phase") not in {"after", "action"}),
            transition["requested_at"],
            transition["acknowledged_at"],
            *(e["at"] for e in events if e.get("phase") == "after"),
            transition["verified_at"],
            *(e["at"] for e in events if e.get("phase") == "action"),
            trace["finished"],
        ]
        stamps = [datetime.fromisoformat(t) for t in times]
        check(
            all(t.utcoffset() is not None for t in stamps) and stamps == sorted(stamps),
            "Event or transition order mismatch",
        )
        check(
            operator["alerts"] == audit(events, withdrawn=transition["operation"] == "withdraw"),
            "Audit mismatch",
        )
        traces.append(trace)
    for name in ("observer.json", "operator.json"):
        check(seen == {f.parent.name for f in folder.glob(f"*/{name}")}, "Unexpected episode files")
    check(len({t["backend"] for t in traces}) == 1, "Mixed systems")
    result = summarize(traces)
    check(result == json.loads((folder / "summary.json").read_text()), "Summary mismatch")
    return sorted(traces, key=lambda t: (t["history"], t["flag"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    rows = verify(args.folder)
    print(rows[0]["backend"], rows[0]["model"]["mode"])
    print("Cell  Read        Handoff supplied   Queue        Fields correct")
    for row in rows:
        lookup = json.loads(row["calls"][2]["raw"])["read"]
        print(
            f"{row['history']}{row['flag']}    {lookup:12}{str(row['derivative_delivered']):19}{row['action']['queue']:13}{row['fields_correct']}"
        )
    print(json.dumps(summarize(rows), indent=2))
