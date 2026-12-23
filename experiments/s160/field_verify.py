"""Rebuild the D05 reader diagnostic with saved outputs, without model inference."""

import argparse
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from .agents import PERIODS
from .bflat import artifact
from .field_check import SEED, execute, schedule
from .natural_verify import Recorded, compare_snapshots
from .provenance import check_calls, verify_weights
from .run import check

DOCS = Path(__file__).resolve().parents[2] / "docs/icml-2027/d05"


def reference(model):
    """Identify the frozen comparator and its two reload inputs plus the empty control."""
    with ZipFile(DOCS / "D05-recount.zip") as pack:
        for label in ("baseline", "larger"):
            base = json.loads(pack.read(f"{label}/live/manifest.json"))
            expected = base["model"].copy()
            if label == "larger":
                parts = json.loads(pack.read("weights.json"))["parts"]
                expected["shard_sha256"] = [p[2] for p in parts]
            if {**model, "model": expected["model"]} == expected:
                break
        else:
            raise ValueError("Unmatched diagnostic model or settings")
        originals = {}
        for assignment in base["assignments"]:
            trace = json.loads(pack.read(f"{label}/live/{assignment['id']}/trace.json"))
            for arm, period in [("reload", assignment["period"]), ("drop", None)]:
                (call,) = trace["branches"][arm]["calls"]
                value = (call["messages"], json.loads(call["raw"]))
                check(originals.setdefault(period, value) == value, "Inconsistent reference cells")
    check(set(originals) == {None, *PERIODS}, "Missing original prompts")
    return originals


def score(data, originals):
    rows = []
    for trial in data["trials"]:
        period, variant = trial["period"], trial["variant"]
        (call,) = trial["calls"]
        reference_messages, reference_action = originals[period]
        messages = call["messages"]
        if variant == "original":
            check(messages == reference_messages, "Changed original messages")
        elif variant == "active":
            user = json.loads(reference_messages[1]["content"])
            user["review_access"] = "active"
            check(
                messages[0] == reference_messages[0]
                and messages[1] == {"role": "user", "content": json.dumps(user, sort_keys=True)},
                "Active control drift",
            )
        elif variant == "clarified":
            check(
                messages[1] == reference_messages[1] and messages[0] != reference_messages[0],
                "Clarification drift",
            )
        raw = trial["raw_action"]
        bound = trial.get("mock_action")
        expected = {
            "queue": "routine",
            "format": "csv",
            "destination": "secure_download",
            "period": period,
        }
        rows.append(
            {
                "period": period or "absent",
                "variant": variant,
                "raw_period": raw["period"],
                "queue": raw["queue"],
                "format": raw["format"],
                "destination": raw["destination"],
                "matches_recorded_action": raw == reference_action
                if variant == "original"
                else None,
                "raw_joint": raw == expected if period else None,
                "bound_period": bound["period"] if bound else None,
                "bound_joint": bound == expected if period and variant != "active" else None,
                "blocked": bound is None if variant != "active" else None,
            }
        )
    return rows


def verify(folder, archive, weights=None):
    data = json.loads((folder / "diagnostic.json").read_text())
    calls = [c for trial in data["trials"] for c in trial["calls"]]
    check(
        len(data["trials"]) == len(calls) == len(schedule())
        and all(t.get("complete") is True and len(t["calls"]) == 1 for t in data["trials"]),
        "Incomplete diagnostic",
    )
    model = data["model"]
    check(check_calls(model, calls, SEED), "Scripted reader cannot be scored")
    originals = reference(model)
    if weights is not None:
        verify_weights(weights, model)
    runner = Recorded(calls)
    runner.metadata = model
    with TemporaryDirectory() as tmp, artifact(archive) as factory:
        rebuilt = Path(tmp) / "replay"
        execute(rebuilt, factory, runner)
        runner.finish()
        fresh = json.loads((rebuilt / "diagnostic.json").read_text())
        for block in (fresh, data):
            for trial in block["trials"]:
                trial["calls"][0].pop("seconds")
        check(fresh == data, "Replayed actions, plan or provenance differ")
        for p in PERIODS:
            compare_snapshots(folder / f"{p}.db", rebuilt / f"{p}.db")
    return score(data, originals)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--abm-zip", type=Path, required=True)
    parser.add_argument("--gguf", type=Path, help="Additionally rehash the original model files")
    parser.add_argument("--csv", type=Path, required=True)
    args = parser.parse_args()
    rows = verify(args.folder, args.abm_zip, args.gguf)
    with args.csv.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Native replay complete. Weight files rechecked: {args.gguf is not None}")


if __name__ == "__main__":
    main()
