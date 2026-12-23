"""Rebuild the published financial development tables, without weights or live services."""

import hashlib
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs/icml-2027"


def run(module, *args):
    return subprocess.check_output(
        [sys.executable, "-m", f"experiments.s160.{module}", *args], cwd=ROOT
    )


def compare(expected, rebuilt):
    assert {p.name for p in expected.iterdir()} == {p.name for p in rebuilt.iterdir()}
    for path in expected.iterdir():
        assert path.read_bytes() == (rebuilt / path.name).read_bytes(), path.name


@pytest.mark.parametrize("study", ["c01", "c03", "c04"])
def test_frozen_inputs(study):
    hashes = (DOCS / study / "frozen.sha256").read_text().splitlines()
    assert hashes
    for line in hashes:
        digest, name = line.split(maxsplit=1)
        path = ROOT / name
        if study == "c01" and path.name == "design.py":
            # Original source retained separately after stopword formatting.
            path = path.with_name("design.as-run.txt")
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, name


@pytest.mark.parametrize("study", ["c01", "c02", "c03", "c04", "d05/balanced", "d05/redis-pilot"])
def test_published_tables(study, tmp_path):
    base = DOCS / study
    inputs, out = tmp_path / "inputs", tmp_path / "rebuilt"
    if study in ("c01", "c03", "d05/balanced"):
        with ZipFile(base / "records.zip") as archive:
            files = archive.namelist()
            assert len(files) == len(set(files))
            assert all(
                not Path(n).is_absolute() and ".." not in Path(n).parts and n.endswith(".json")
                for n in files
            )
            archive.extractall(inputs)
    if study == "c01":
        run("complaints.analysis", inputs, out)
        assert run("complaints.audit", base) == (base / "audit.json").read_bytes()
        assert run("complaints.recheck", inputs) == (base / "redact-repeats.json").read_bytes()
    elif study == "c02":
        run("complaints.recount_screen", base / "screen.zip", out)
    elif study == "c03":
        run("reader_diagnostic.analysis", inputs, out)
        (out / "check.json").write_bytes(
            run("reader_diagnostic.crosscheck", inputs, out / "summary.json")
        )
        (out / "pattern_counts.txt").write_bytes(
            run("reader_diagnostic.patterns", out / "calls.csv", out / "patterns.csv")
        )
    elif study == "c04":
        run("payment_reader.score", base / "phi", out)
        (out / "check.json").write_bytes(run("payment_reader.crosscheck", base / "phi", out))
    elif study == "d05/balanced":
        run("balanced.score", inputs, out)
    else:
        run("influence_verify", base, out)
    compare(base / "tables", out)
