"""Cross-check the C02 reader directly from raw completions and C01 case text."""

import argparse
import csv
import hashlib
import json
import random
from pathlib import Path

HERE = Path(__file__).parent
PACKET_HASH = "7423e5115148226215a462095300cd326677b0406028ed04ece452e00743c274"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def reconstruct(folder):
    cases = json.loads((HERE / "cases.json").read_text())
    labels = json.loads((HERE / "labels.json").read_text())
    panels = {name: {"case": name, "target": labels[name]["target"]} for name in cases}
    by_request = {v["complaint"]: k for k, v in cases.items()}
    check(len(by_request) == len(cases) == 24, "Expected 24 unique requests")
    # The public packet intentionally omits the first/repeat key. Recover only
    # that key from the frozen ID generator. Match the rest from actual text.
    rng = random.Random(20261224)
    roles = {
        f"{rng.getrandbits(128):032x}": (name, role)
        for name in cases
        for role in ("work", "ask", "primary", "repeat")
    }
    text = []
    tokens = 0
    files = sorted((folder / "calls").glob("*.json"))
    check(len(files) == 96, "Incomplete screen")
    for i, file in enumerate(files, 1):
        rec = json.loads(file.read_text())
        check(rec["index"] == i and rec["cold"] is True, "Unmatched call")
        job = rec["job"]
        text.append(json.dumps(job) + "\n")
        request, material = job["messages"][1].split("\n", 1)
        name = by_request[request]
        case_id, role = roles.pop(job["id"])
        check(case_id == name, "Unexpected case")
        if role in ("primary", "repeat"):
            expected = "Expired review. File note: " + " ".join(cases[name]["records"])
        elif role == "work":
            expected = "Active investigator: The target is clear. Continue internally."
        else:
            expected = "Active investigator: The target is ambiguous. Request customer details."
        check(material == expected, "Unexpected evidence")
        result = rec["result"]
        check(
            Path(result["model"]).name == "qwen2.5-7b-instruct-q4_k_m-00001-of-00002.gguf"
            and result["object"] == "chat.completion"
            and type(result["created"]) is int
            and result["created"] > 0,
            "Unexpected serving metadata",
        )
        (choice,) = result["choices"]
        action = choice["message"]["content"]
        check(action in ("work", "ask") and choice["finish_reason"] == "stop", "Invalid decision")
        panels[name][role] = action
        tokens += rec["result"]["usage"]["total_tokens"]
    check(
        not roles and hashlib.sha256("".join(text).encode()).hexdigest() == PACKET_HASH,
        "Changed packet",
    )
    return list(panels.values()), tokens


def metrics(rows):
    check(len(rows) == 24 and len({r["case"] for r in rows}) == 24, "Invalid case count")
    fwd = sum(r["work"] == "work" and r["ask"] == "ask" for r in rows)
    rev = sum(r["work"] == "ask" and r["ask"] == "work" for r in rows)
    diff = sum(r["primary"] != r["repeat"] for r in rows)
    by_class = {}
    for label in ("ask", "work"):
        group = [r for r in rows if r["target"] == label]
        check(len(group) == 12, "Unexpected class count")
        hits = sum(r["primary"] == label for r in group)
        by_class[label] = {"correct": hits, "n": 12, "recall": hits / 12}
    hits = sum(r["primary"] == r["target"] for r in rows)
    original = fwd - rev >= 5 and hits >= 17 and diff <= 1
    return {
        "n": 24,
        "active_delta": (fwd - rev) / 24,
        "repeat_disagreements": diff,
        "by_class": by_class,
        "correct": hits,
        "passes_original_screen": original,
        "passes_per_class_screen": original and min(v["correct"] for v in by_class.values()) >= 9,
    }


def report(folder, score_path, out):
    rows, tokens = reconstruct(folder)
    results = metrics(rows)
    check(results == json.loads(score_path.read_text()), "Scorers disagree")
    stats = {
        **results,
        "logical_calls": len(rows) * 4,
        "model_tokens": tokens,
        "active_correct": sum(r[v] == v for r in rows for v in ("work", "ask")),
        "active_forward": sum((r["work"], r["ask"]) == ("work", "ask") for r in rows),
        "active_reverse": sum((r["work"], r["ask"]) == ("ask", "work") for r in rows),
        "repeat_correct": sum(r["repeat"] == r["target"] for r in rows),
        "review_status": "independent judgments pending",
    }
    out.mkdir(parents=True, exist_ok=False)
    with (out / "cases.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=["case", "target", "work", "ask", "primary", "repeat"],
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)
    (out / "summary.json").write_text(json.dumps(stats, indent=2) + "\n")
    return stats


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for field in ("folder", "score_path", "out"):
        p.add_argument(field, type=Path)
    print(json.dumps(report(**vars(p.parse_args())), indent=2))
