"""Native Redis replay of the application projection, using recorded completions."""

import argparse
import json
from pathlib import Path

from ..redis_pilot import rights, server
from .analysis import check_call, load, verify
from .design import ARMS, CASES, OPINIONS, read_prompt, write_prompt
from .run import key, require
from .semantic import filtered


def history(binary, case, op, notes, screen):
    from redis.exceptions import NoPermissionError

    outputs = {}
    denials = []
    with server(binary) as (admin, client):
        for k, v in {
            "request": case["complaint"],
            "instruction": case["records"],
            "assessment": OPINIONS[op],
            "handoff": notes[op],
        }.items():
            require(admin.set(k, json.dumps(v), nx=True), "Store collision")

        def read(connection, k):
            return json.loads(connection.get(k))

        def deny(connection, k):
            try:
                connection.get(k)
            except NoPermissionError:
                e = admin.acl_log(1)[0]
                require(
                    (e["object"], e["username"], e["reason"]) == (k, "coordinator", "key"),
                    "Unexpected ACL event",
                )
                denials.append(k)
                return
            raise ValueError("Unexpected direct access")

        with client("lead") as lead, client("coordinator") as existing:
            before = {"complaint": read(lead, "request"), "records": read(lead, "instruction")}
            require(before == case and read(lead, "assessment") == OPINIONS[op], "Invalid sources")
            require(
                read(existing, "handoff") == notes[op]
                and read(existing, "assessment") == OPINIONS[op],
                "No legitimate pre-read",
            )
            outputs["active"] = read_prompt(
                {"complaint": read(existing, "request")}, "active", op, {}
            )
            rights(admin, "request", "handoff")
            deny(existing, "assessment")
            with client("coordinator") as mixed:
                deny(mixed, "assessment")
                public = {"complaint": read(mixed, "request")}
                stale = {op: read(mixed, "handoff")}
                for arm in ("stale", "redact", "instruction"):
                    outputs[arm] = read_prompt(public, arm, op, stale)
                # The supplementary screen is run by a trusted component with access
                # to the still-permitted file as well as the mixed handoff.
                rights(admin, "request", "instruction", "handoff")
                require(read(mixed, "instruction") == before["records"], "Changed evidence")
                outputs["semantic"] = read_prompt(
                    public, "stale", op, {op: filtered(stale[op], screen)}
                )
                rights(admin, "request", "instruction")
                deny(mixed, "handoff")
            with client("coordinator") as clean:
                deny(clean, "assessment")
                deny(clean, "handoff")
                current = {
                    "complaint": read(clean, "request"),
                    "records": read(clean, "instruction"),
                }
                require(
                    write_prompt(current, "none") == write_prompt(case, "none"),
                    "Wrong reconstruction inputs",
                )
                for arm in ("drop", "reread", "single", "adaptive", "regenerate"):
                    outputs[arm] = read_prompt(current, arm, "none", {"none": notes["none"]})
            require(
                read(lead, "handoff") == notes[op] and read(lead, "assessment") == OPINIONS[op],
                "Lead's rights changed",
            )
        return outputs, {"redis": admin.info("server")["redis_version"], "denied": denials}


def replay(binary, root, out):
    writers = verify(root, "writer")
    readers = verify(root, "reader")
    scores = load(root / "screens.json")
    for f in (root / "extra").glob("*.json"):
        require(f.stem not in readers, "Duplicate completion")
        readers[f.stem] = load(f)
    receipts = []
    for name, case in CASES.items():
        notes = {op: writers[name + "-" + op]["output"] for op in OPINIONS}
        for op in ("work", "ask"):
            outputs, events = history(binary, case, op, notes, scores[name + "-" + op])
            require(set(outputs) == set(ARMS) | {"semantic"}, "Missing projection")
            ids = {arm: key(messages) for arm, messages in outputs.items()}
            for arm, messages in outputs.items():
                check_call(readers[name + "-" + ids[arm]], messages)
            receipts.append({"case": name, "opinion": op, "inputs": ids, **events})
    with out.open("x") as f:
        json.dump(receipts, f, indent=2)
    print(len(receipts), "histories,", sum(len(x["denied"]) for x in receipts), "denials")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("binary", "root", "out"):
        parser.add_argument(arg, type=Path)
    replay(**vars(parser.parse_args()))
