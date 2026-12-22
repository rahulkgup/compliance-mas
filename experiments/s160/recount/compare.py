"""Match by synthetic world and branch. Run after replay of both development blocks."""

import csv
import json
import sys
from pathlib import Path

if __package__:
    from .check_counts import ARMS, audit, require
else:
    from check_counts import ARMS, audit, require


def data(path):
    return json.loads(path.read_text())


def block(folder):
    m = data(folder / "metrics.json")
    manifest = data(folder / "live/manifest.json")
    require(
        m["native_replay"]
        and m["model"] == manifest["model"]
        and m["calls"] == 64
        and m["actions"] == 48,
        "Replay / manifest mismatch",
    )
    require(
        m["model"]["real_agents"] is True
        and m["model"]["mode"] == "local"
        and m["model"]["seed"] == manifest["seed"] == 20261218
        and m["model"]["temperature"] == 0
        and m["model"]["context"] == 2048
        and m["model"]["max_tokens"] == 144
        and m["model"]["llama_cpp_python"] == "0.3.8"
        and manifest["experiment"] == "s160-utility-v1",
        "Unexpected model or protocol",
    )
    checks, messages, rows = audit(folder, manifest, m)
    assignments = [{k: v for k, v in a.items() if k != "id"} for a in manifest["assignments"]]
    checks["source_only_specialist_when_expired"] = sum(
        rows[p, "exposed", 1, "source_only"]["queue"] == "specialist"
        for p in ("2025-Q1", "2025-Q2")
    )
    checks["active_specialist"] = sum(
        rows[p, "exposed", 1, "keep"]["queue"] == "specialist" for p in ("2025-Q1", "2025-Q2")
    )
    checks["recovery_triples_same_action"] = sum(
        len({json.dumps(rows[k[:3] + (arm,)], sort_keys=True) for arm in ARMS[-3:]}) == 1
        for k in rows
        if k[-1] == "reload"
    )
    for key in ("model", "sha256", "shard_sha256"):
        manifest["model"].pop(key, None)
    manifest["assignments"] = assignments
    return manifest, messages, rows, checks, m


def main(one, seven, out):
    a, b = block(one), block(seven)
    require(a[0] == b[0], "Workflow, schedule or decoding mismatch")
    require(a[1].keys() == b[1].keys(), "Incomplete pairs")
    require(
        a[4]["model"]["sha256"]
        == "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e",
        "Baseline identity",
    )
    require(
        b[4]["model"]["sha256"]
        == "dfce12e3862a5283ccfb88221b48480e58745165de856439950d0f22590580db",
        "7B first shard identity",
    )
    shards = b[4]["model"].get("shard_sha256")
    if shards is not None:
        require(
            shards
            == [
                b[4]["model"]["sha256"],
                "539cf93f78e887edea1c04e2d7d8cdaca9d01dae9c9025bcb8accbe29df3d72a",
            ],
            "7B shard identity",
        )
    match = {k: a[1][k] == b[1][k] for k in a[1]}
    summary = {
        "1.5B": a[3],
        "7B": b[3],
        "same_messages": sum(match.values()),
        "same_reader_messages": sum(match[k] for k in a[2]),
    }
    with (out / "paired.csv").open("w", newline="") as file:
        writer = csv.writer(file)
        fields = ["queue", "period", "format", "destination"]
        writer.writerow(
            ["target_period", "history", "flag", "arm", "identical_messages"]
            + [size + "_" + f for size in ["1.5B", "7B"] for f in fields]
        )
        for k in sorted(a[2]):
            writer.writerow([*k, match[k]] + [z[2][k][f] for z in (a, b) for f in fields])
    with (out / "comparison.csv").open("w", newline="") as file:
        fields = [
            "decisions",
            "period_in_input",
            "matching_private_value",
            "utility",
            "supported_utility",
            "route_correct",
            "joint",
            "adjusted_contrast",
            "reads",
            "replacement_writes",
            "refusals",
            "unknown_period",
            "reader_tokens",
        ]
        writer = csv.writer(file)
        writer.writerow(["arm", "model", *fields])
        for arm in ARMS:
            for label, z in [("1.5B", a), ("7B", b)]:
                writer.writerow([arm, label, *[z[4]["metrics"][arm][f] for f in fields]])
    (out / "comparison.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
