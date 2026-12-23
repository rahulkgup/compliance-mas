"""Offline two-scorer verification and matched comparison with the frozen C01 reader."""

import argparse
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from .analysis import interval
from .design import ROOT
from .qualify import score
from .reader_audit import report
from .run import require
from .screen import digest, read

C01 = ROOT.parents[2] / "docs/icml-2027/c01"


def paired(cases, baseline):
    require(len(cases) == len(baseline) == 24, "Expected 24 pairs")
    rows = []
    for r in cases:
        name = r["case"]
        original = baseline[name]
        require(original in ("work", "ask"), "Invalid baseline")
        change = int(r["primary"] == r["target"]) - int(original == r["target"])
        rows.append({**r, "phi_full_file": original, "accuracy_change": change})
    require({r["case"] for r in rows} == baseline.keys(), "Unmatched complaints")
    differences = [r["accuracy_change"] for r in rows]
    stats = {
        "prior_correct": sum(r["phi_full_file"] == r["target"] for r in rows),
        "now_correct": sum(r["primary"] == r["target"] for r in rows),
        "improved": differences.count(1),
        "worsened": differences.count(-1),
        "unchanged": differences.count(0),
        "accuracy_difference": sum(differences) / 24,
        "descriptive_95_interval": list(interval(differences)),
    }
    return stats, rows


def recount(archive, out):
    with TemporaryDirectory() as temp:
        folder = Path(temp)
        with ZipFile(archive) as z:
            expected = {"manifest.json", *(f"calls/{i:03}.json" for i in range(1, 97))}
            require(
                set(z.namelist()) == expected and len(z.namelist()) == len(expected),
                "Wrong archive",
            )
            z.extractall(folder)
        results = read(folder)
        responses = folder / "responses.jsonl"
        responses.write_text("".join(json.dumps(r) + "\n" for r in results))
        first = score(responses)
        path = folder / "score.json"
        path.write_text(json.dumps(first))
        report(folder, path, out)
        (out / "responses.jsonl").write_bytes(responses.read_bytes())
        (out / "score.json").write_text(json.dumps(first, indent=2) + "\n")
    with (out / "cases.csv").open() as f:
        cases = list(csv.DictReader(f))
    prior = C01 / "tables/diagnostics.csv"
    require(
        digest(prior) == "28811c8f9d03e7c3919780fce0741aa8af3415e1c9a9ae80f75683de18202ed4",
        "C01 baseline changed",
    )
    with prior.open() as f:
        baseline = {r["case"]: r["reread"] for r in csv.DictReader(f)}
    stats, rows = paired(cases, baseline)
    (out / "comparison.json").write_text(json.dumps(stats, indent=2) + "\n")
    with (out / "paired.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print("Both scorers agree for 24 matched complaints and all 96 calls.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("out", type=Path)
    recount(**vars(parser.parse_args()))
