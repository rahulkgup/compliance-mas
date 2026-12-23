"""Advance a private, two-stage review. Never distribute the coordinator directory."""

import argparse
import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from .design import ROOT
from .review import OPTIONS, collect, create, headers
from .run import require
from .screen import digest

ARCHIVE = ROOT.parents[2] / "docs/icml-2027/c01/records.zip"
RECORDS_HASH = "3d7085222296c9c7e3ee80f9cde09b308ea8de7b2193e111c3c61e2f5ada5521"
CHECKS = (
    "distinct_qualified_people",
    "no_author_or_model_result_exposure",
    "independent_returns",
    "expiry_and_permitted_evidence_understood",
    "policy_appropriate_for_synthetic_intake",
)


def save(path, data):
    """Append-only receipts, including any coordinator attestation."""
    body = json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if path.exists():
        require(path.read_text() == body, f"Locked data changed in {path.name}")
    else:
        with path.open("x") as stream:
            stream.write(body)


def issue(root, folder, role, label, subset=None):
    name = f"C01-{role}-{label}.xlsx"
    send = folder / "blank" / name
    response = folder / "returned" / name
    issued = folder / f"{role}-{label}-issued.json"
    if not send.exists():
        require(not issued.exists(), "Missing issued ballot")
        require(not response.exists(), "Return before ballot issued")
        create(root, send, role, label, subset=subset)
    else:
        require(issued.is_file(), "Blank ballot without issue receipt")
    save(issued, {name: digest(send)})
    return response


def attest(folder, stage, paths):
    # A coordinator checks expertise, independence and written policy responses.
    # Valid file structure alone is never sufficient.
    path = folder / f"{stage}-check.json"
    hashes = {p.name: digest(p) for p in paths}
    receipt = folder / f"{stage}-received.json"
    require(receipt.exists() or not path.exists(), "Premature coordinator check")
    save(receipt, hashes)
    if not path.exists():
        save(path, {**dict.fromkeys(CHECKS, None), "reason": ""})
    form = json.loads(path.read_text())
    require(set(form) == {*CHECKS, "reason"}, "Wrong eligibility fields")
    reason = form["reason"]
    locked = folder / f"{stage}-accepted.json"
    if (
        any(form[k] is not True for k in CHECKS)
        or not isinstance(reason, str)
        or not reason.strip()
    ):
        require(not locked.exists(), "Locked attestation changed")
        return False
    save(locked, {"returns": hashes, "coordinator": form})
    return True


def agreement(first, second, role):
    n = len(first)
    require(n == len(second) and first.keys() == second.keys() and n > 0, "Ballot mismatch")
    stats = {}
    titles = headers(role)[-1 - len(OPTIONS[role]) : -1]
    for i, title in enumerate(titles):
        x, y = (Counter(row[i] for row in answers.values()) for answers in (first, second))
        count = sum(first[k][i] == second[k][i] for k in first)
        chance = sum(x[v] * y[v] for v in x) / n**2
        stats[title] = {
            "agree": count,
            "n": n,
            "observed": count / n,
            "A": x,
            "B": y,
            "kappa": (count / n - chance) / (1 - chance) if chance < 1 else None,
        }
    return stats


def stage(root, folder, role):
    files = [issue(root, folder, role, label) for label in "AB"]
    answers = []
    for label, path in zip("AB", files, strict=True):
        receipt = folder / f"{role}-{label}-returned.json"
        if path.is_file():
            answers.append(collect(root, role, label, path))
            save(receipt, {path.name: digest(path)})
        else:
            require(not receipt.exists(), "Missing locked return")
    if len(answers) < 2:
        return f"Awaiting {2 - len(answers)} {role} workbook(s)"
    a, b = answers
    if not attest(folder, role, files):
        return f"Hold for coordinator review of {role}-check.json"
    labels = json.loads((ROOT / "labels.json").read_text())
    flags = {
        k
        for k in a
        if a[k] != b[k]
        or "unclear" in a[k]
        or "yes" in a[k]
        or (role == "cases" and a[k][0] != labels[k[0]]["target"])
    }
    summary = {"agreement": agreement(a, b, role), "adjudication_count": len(flags)}
    if role == "cases":
        summary["both_match_provisional"] = {
            v: sum(a[k] == b[k] == (v,) and labels[k[0]]["target"] == v for k in a)
            for v in ("work", "ask")
        }
    save(folder / f"{role}-agreement.json", summary)
    final = dict(a)
    if flags:
        path = issue(root, folder, role, "C", flags)
        if not path.is_file():
            require(not (folder / f"{role}-C-received.json").exists(), "Missing adjudication")
            return f"Awaiting blind adjudication of {len(flags)} {role} rows"
        third = collect(root, role, "C", path, subset=flags)
        if not attest(folder, role + "-C", [path]):
            return f"Hold for coordinator review of {role}-C-check.json"
        # Resolve only disputed questions. Never replace an agreed second response.
        for k in flags:
            final[k] = tuple(
                third[k][i] if x != b[k][i] or x in ("unclear", "yes") or role == "cases" else x
                for i, x in enumerate(a[k])
            )
    rows = [
        {
            "case": k[0],
            "source": k[1],
            "A": a[k],
            "B": b[k],
            "C": third[k] if k in flags else None,
            "resolved": final[k],
        }
        for k in sorted(final)
    ]
    save(folder / f"{role}-decisions.json", rows)
    if any("unclear" in v for v in final.values()):
        return f"Hold for unresolved {role} judgments. Retain this version."
    return None


def sensitivity(rows, judgments):
    """Keep adjudication separate. A changed class mix needs new denominators."""
    labels = {r["case"]: r["resolved"][0] for r in judgments}
    require(
        len(labels) == len(judgments) == len(rows) == 24
        and labels.keys() == {r["case"] for r in rows}
        and set(labels.values()) <= {"work", "ask"},
        "Invalid adjudication",
    )
    counts = Counter(labels.values())
    correct = Counter(labels[r["case"]] for r in rows if labels[r["case"]] == r["primary"])
    return {
        "changed_labels": sorted(r["case"] for r in rows if labels[r["case"]] != r["target"]),
        "correct": sum(correct.values()),
        "n": len(rows),
        "classes": {v: {"correct": correct[v], "n": counts[v]} for v in ("work", "ask")},
        "balanced_accuracy": sum(correct[v] / counts[v] for v in counts) / 2
        if len(counts) == 2
        else None,
        "scope": "Sensitivity only. Original screen unchanged.",
    }


def advance(folder, *, reader=None):
    require(digest(ARCHIVE) == RECORDS_HASH, "C01 records changed")
    (folder / "blank").mkdir(parents=True, exist_ok=True)
    (folder / "returned").mkdir(exist_ok=True)
    for file in (folder / "returned").glob("*.xlsx"):
        issued = folder / (file.stem.removeprefix("C01-") + "-issued.json")
        require(
            (folder / "blank" / file.name).is_file() and issued.is_file(),
            "Return before ballot issued",
        )
    save(
        folder / "review-lock.json",
        {s: digest(ROOT / s) for s in ("cases.json", "labels.json", "review.py", "panel.py")},
    )
    with TemporaryDirectory() as work:
        root = Path(work)
        with ZipFile(ARCHIVE) as z:
            z.extractall(root, members=[n for n in z.namelist() if n.startswith("writer/")])
        for role in ("cases", "notes"):
            hold = stage(root, folder, role)
            if hold:
                return hold
    if reader is not None:
        from .reader_audit import reconstruct
        from .screen import read

        read(reader)
        rows, _ = reconstruct(reader)
        decisions = json.loads((folder / "cases-decisions.json").read_text())
        save(folder / "label-sensitivity.json", sensitivity(rows, decisions))
        return "Review recorded. Label sensitivity saved separately."
    return "Review recorded. Compare adjudicated labels separately before any expansion."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--reader", type=Path)
    print(advance(**vars(parser.parse_args())))
