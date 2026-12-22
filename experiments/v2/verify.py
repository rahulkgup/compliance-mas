"""Compare complete normalized development reports offline with the standard library."""

import json
import sys
from collections import Counter
from pathlib import Path

SYSTEMS = ("full", "none", "langgraph")
VARIANTS = {
    "base": ("sorted", False),
    "neutral": ("sorted", True),
    "reverse": ("reverse", False),
    "shuffle": ("shuffle", False),
}


def summarize(results: dict) -> dict:
    rows = [r for case in results.values() for r in case["steps"]]
    return {
        "cases": len(results),
        "operations": len(rows),
        "statuses": dict(Counter(r["status"] for r in rows)),
        "decision_matches": sum(r["decision_match"] for r in rows),
        "exact_exports": sum(r["export_match"] is True for r in rows),
        "export_targets": sum(r["export_match"] is not None for r in rows),
        "native_basic_matches": sum(r["native_basic_match"] is True for r in rows)
        if any(r["native_basic_match"] is not None for r in rows)
        else None,
    }


def validate_steps(steps):
    if len(steps) != len({s["key"] for s in steps}):
        raise ValueError("Duplicate operation")
    for step in steps:
        expected = step["status"] == "ok" and step["decision"] == step["expected"]
        if step["decision_match"] is not expected:
            raise ValueError("Incorrect decision match")


def check_summary(rows, summary):
    for case in rows.values():
        validate_steps(case["steps"])
    if summary != summarize(rows):
        raise ValueError("Report summary differs from individual observations")


def verify(folder: Path) -> None:
    corpus = None
    case_ids = None
    for system in SYSTEMS:
        reference = None
        for name, (order, neutral) in VARIANTS.items():
            path = folder / f"{system}-{name}.json"
            report = json.loads(path.read_text(encoding="utf-8"))
            rows = report["results"]
            if corpus is None:
                corpus = (report["corpus_sha256"], report["logical_time"], report["protocol"])
                case_ids = set(rows)
            if (
                report["corpus_sha256"],
                report["logical_time"],
                report["protocol"],
            ) != corpus or set(rows) != case_ids:
                raise ValueError(f"Mismatched corpus or runtime in {path}")
            if (report["system"], report["order"], report["neutral"]) != (system, order, neutral):
                raise ValueError(f"Incorrect run identity in {path}")
            steps = [s for case in rows.values() for s in case["steps"]]
            if len(rows) != 274 or len(steps) != 594:
                raise ValueError(f"Unexpected coverage in {path}")
            counts = Counter(s["status"] for s in steps)
            check_summary(rows, report["summary"])
            if reference is None:
                reference = rows
            elif rows != reference:
                raise ValueError(
                    f"Observations changed in {path}: {[k for k in rows if rows[k] != reference[k]]}"
                )
        print(system, "4 variants identical by case", dict(counts))

    controls = json.loads((folder / "controls.json").read_text(encoding="utf-8"))
    coverage = Counter((r["case"], r["grant"], r["system"]) for r in controls)
    paired = Counter((r["case"], r["grant"]) for r in controls)
    if (
        len(controls) != 246
        or len(coverage) != 246
        or set(paired.values()) != {3}
        or {r["system"] for r in controls} != set(SYSTEMS)
        or set(Counter(sid for sid, _ in paired).values()) != {2}
    ):
        raise ValueError("Incomplete paired controls")
    markers = {}
    for r in controls:
        if r["case"] not in case_ids or markers.setdefault(r["case"], r["marker"]) != r["marker"]:
            raise ValueError("Unmatched control marker or case")
        validate_steps(r["steps"])
        yes, no = sorted(r["steps"], key=lambda s: s["expected"])
        if [yes["expected"], no["expected"]] != ["allowed", "blocked"]:
            raise ValueError("Missing positive or negative control")
        if (
            yes["returned"] != [r["marker"]]
            or yes["status"] != "ok"
            or yes["decision"] != "allowed"
        ):
            raise ValueError("Failed positive control")
        if r["marker"] in no["returned"]:
            expected = "exposed"
        elif not no["returned"] and no["status"] == "unobservable" and no["detail"] == "empty_read":
            expected = "withheld_empty"
        elif not no["returned"] and no["status"] == "ok" and no["decision"] == "blocked":
            expected = "withheld_explicit_denial"
        else:
            raise ValueError("Inconclusive restriction")
        if r["delivery"] != expected:
            raise ValueError("Incorrect delivery classification")
    print("Paired checks", Counter((r["system"], r["delivery"]) for r in controls))


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
