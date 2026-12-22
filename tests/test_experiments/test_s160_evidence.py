"""Regression checks for split model provenance and the published utility comparison."""

import hashlib
import json
import zipfile
from pathlib import Path

import pytest
from experiments.s160 import provenance
from experiments.s160.recount import compare

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs/icml-2027/d05"


def test_split_weights_and_historical_identity(tmp_path, monkeypatch):
    first, second = (tmp_path / f"test-{n:05d}-of-00002.gguf" for n in (1, 2))
    first.write_bytes(b"first")
    second.write_bytes(b"second")
    identity = provenance.weight_identity(first)
    hashes = [hashlib.sha256(p.read_bytes()).hexdigest() for p in (first, second)]
    assert identity == {"sha256": hashes[0], "shard_sha256": hashes}
    provenance.verify_weights(first, identity)
    with pytest.raises(ValueError, match="first GGUF"):
        provenance.weight_identity(second)
    historical = {"sha256": hashes[0]}
    with pytest.raises(ValueError, match="fingerprint"):
        provenance.verify_weights(first, historical)
    second.write_bytes(b"altered")
    with pytest.raises(ValueError, match="fingerprint"):
        provenance.verify_weights(first, identity)
    monkeypatch.setattr(provenance, "_QWEN7", tuple(hashes))
    with pytest.raises(ValueError, match="pinned"):
        provenance.verify_weights(first, historical)
    second.write_bytes(b"second")
    provenance.verify_weights(first, historical)
    second.unlink()
    with pytest.raises(FileNotFoundError):
        provenance.verify_weights(first, historical)
    renamed = first.rename(tmp_path / "renamed.gguf")
    with pytest.raises(ValueError, match="pinned"):
        provenance.verify_weights(renamed, historical)


def test_single_file_weights_keep_existing_identity(tmp_path):
    path = tmp_path / "model.gguf"
    path.write_bytes(b"model")
    model = {"sha256": hashlib.sha256(b"model").hexdigest()}
    assert provenance.weight_identity(path) == model
    provenance.verify_weights(path, model)
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="fingerprint"):
        provenance.verify_weights(path, model)


@pytest.fixture
def study(tmp_path):
    with zipfile.ZipFile(DOCS / "D05-recount.zip") as package:
        package.extractall(tmp_path)
    return tmp_path


def test_published_comparison_reproducible(study):
    scripts = ROOT / "experiments/s160/recount"
    for name in ("compare.py", "check_counts.py"):
        assert (study / name).read_bytes() == (scripts / name).read_bytes()
    for line in (study / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ", 1)
        assert hashlib.sha256((study / name).read_bytes()).hexdigest() == digest
    weights = compare.data(DOCS / "D05-7B-weights.json")
    assert weights == compare.data(study / "weights.json")
    assert tuple(part[2] for part in weights["parts"]) == provenance._QWEN7
    out = study / "recount"
    out.mkdir()
    compare.main(study / "baseline", study / "larger", out)
    for name, published in (
        ("comparison.csv", "D05-model-comparison.csv"),
        ("comparison.json", "D05-model-comparison.json"),
        ("paired.csv", "D05-paired-decisions.csv"),
    ):
        assert (out / name).read_bytes() == (study / name).read_bytes()
        assert (out / name).read_text() == (DOCS / published).read_text()
    for model, published in (
        ("baseline", "D05-financial-utility.json"),
        ("larger", "D05-7B-metrics.json"),
    ):
        assert compare.data(study / model / "metrics.json") == compare.data(DOCS / published)


@pytest.mark.parametrize(
    "field",
    [
        "reads",
        "replacement_writes",
        "reader_tokens",
        "refusals",
        "unknown_period",
        "decisions",
        "neutral_contrast",
    ],
)
def test_recount_rejects_changed_totals(study, field):
    root = study / "larger"
    path = root / "metrics.json"
    totals = compare.data(path)
    totals["metrics"]["reload"][field] = 9000
    path.write_text(json.dumps(totals))
    with pytest.raises(ValueError, match="Arm metrics"):
        compare.block(root)


@pytest.mark.parametrize(
    "change, error",
    [
        ("actor", "Read receipt"),
        ("inventory", "Inventory"),
        ("role", "Call identity"),
        ("assignment", "Assignment mismatch"),
        ("cost", "CSV mismatch"),
        ("probe", "Grant observation"),
    ],
)
def test_recount_rejects_mismatched_evidence(study, change, error):
    root = study / "baseline"
    path = next((root / "live").glob("*/trace.json"))
    record = compare.data(path)
    trial = record["branches"]["prune"]
    if change == "actor":
        trial["reads"][2]["actor"] = "coordinator"
    elif change == "inventory":
        path = root / "live/inventory.json"
        record = compare.data(path)
        record[0]["complete"] = False
    elif change == "role":
        record["calls"][1]["role"] = "period_writer"
    elif change == "assignment":
        record["flag"] = 1 - record["flag"]
    elif change == "probe":
        trial["after"]["hits"]["coordinator"]["handoff"] = True
    elif change == "cost":
        path = root / "observations.csv"
        text = path.read_text().splitlines()
        fields = text[1].split(",")
        fields[text[0].split(",").index("reads")] = "9000"
        text[1] = ",".join(fields)
        path.write_text("\n".join(text))
    if change != "cost":
        path.write_text(json.dumps(record))
    with pytest.raises(ValueError, match=error):
        compare.block(root)
