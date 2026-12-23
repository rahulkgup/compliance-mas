"""C02 fixed 7B reader screen. One physical completion per packet row."""

import argparse
import hashlib
import json
import math
import time
from pathlib import Path

from .design import ROOT
from .qualify import design
from .run import GRAMMAR, SEED, key, require

PACKET = "7423e5115148226215a462095300cd326677b0406028ed04ece452e00743c274"
SOURCES = (
    "SCREEN.md",
    "weights7.json",
    "screen.py",
    "design.py",
    "cases.json",
    "labels.json",
    "qualify.py",
    "run.py",
)
WEIGHTS = json.loads((ROOT / "weights7.json").read_text())["parts"]
SETTINGS = {"n_threads": 2, "n_threads_batch": 2, "n_ctx": 1024, "seed": SEED}
DECODE = {"temperature": 0, "repeat_penalty": 1.0, "max_tokens": 8, "seed": SEED}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def packet():
    jobs = [
        {"id": uid, "messages": msg, "input_sha256": key(msg)} for uid, _, _, _, msg in design()
    ]
    data = "".join(json.dumps(j) + "\n" for j in jobs).encode()
    require(hashlib.sha256(data).hexdigest() == PACKET, "Packet drift")
    return jobs


def manifest():
    hashes = {s: digest(ROOT / s) for s in SOURCES}
    require(
        hashes["labels.json"] == "d3b2c6590c51d5d8d0607301f2bfea0f51bd883124986fde2fdb83a64986b257",
        "Reference drift",
    )
    return {
        "sources": hashes,
        "packet": PACKET,
        "llama_cpp": "0.3.8",
        "weights": WEIGHTS,
        "settings": SETTINGS,
        "decode": DECODE,
        "grammar": GRAMMAR,
        "clear_kv_each_call": True,
    }


def validate(row, index, job):
    require(row["index"] == index and row["job"] == job and row["cold"] is True, "Wrong assignment")
    duration = row["seconds"]
    require(
        type(duration) in (float, int) and math.isfinite(duration) and duration >= 0,
        "Invalid duration",
    )
    result = row["result"]
    (choice,) = result["choices"]
    msg = choice["message"]
    require(
        choice["finish_reason"] == "stop"
        and msg["role"] == "assistant"
        and msg["content"] in ("work", "ask"),
        "Invalid completion",
    )
    a, b, c = [result["usage"][k] for k in ("prompt_tokens", "completion_tokens", "total_tokens")]
    require(
        all(type(x) is int and x > 0 for x in (a, b, c)) and a + b == c <= 1024 and b <= 8,
        "Bad usage",
    )
    return {"id": job["id"], "input_sha256": job["input_sha256"], "action": msg["content"]}


def read(folder, *, partial=False):
    require(json.loads((folder / "manifest.json").read_text()) == manifest(), "Manifest drift")
    jobs = packet()
    files = sorted(p.name for p in (folder / "calls").iterdir())
    require(
        files == [f"{i:03}.json" for i in range(1, len(files) + 1)] and len(files) <= len(jobs),
        "Not a contiguous run",
    )
    require(partial or len(files) == len(jobs), "Incomplete screen")
    rows = []
    ids = set()
    for i, name in enumerate(files, 1):
        row = json.loads((folder / "calls" / name).read_text())
        rows.append(validate(row, i, jobs[i - 1]))
        rid = row["result"]["id"]
        require(isinstance(rid, str) and rid and rid not in ids, "Repeated completion ID")
        ids.add(rid)
    return rows


def run(folder, weights):
    import llama_cpp as lc

    meta = manifest()
    require(lc.__version__ == meta["llama_cpp"], "Library mismatch")
    for name, size, sha in WEIGHTS:
        path = weights / name
        require(path.stat().st_size == size and digest(path) == sha, "Shard mismatch")
    if not folder.exists():
        (folder / "calls").mkdir(parents=True)
        (folder / "manifest.json").write_text(json.dumps(meta, indent=2) + "\n")
    done = len(read(folder, partial=True))
    model = lc.Llama(model_path=str(weights / WEIGHTS[0][0]), verbose=False, **SETTINGS)
    grammar = lc.LlamaGrammar.from_string(GRAMMAR, verbose=False)
    for i, job in enumerate(packet(), 1):
        if i <= done:
            continue
        messages = [
            {"role": role, "content": text}
            for role, text in zip(("system", "user"), job["messages"], strict=True)
        ]
        model.reset()
        model._ctx.kv_cache_clear()
        t = time.monotonic()
        result = model.create_chat_completion(messages=messages, grammar=grammar, **DECODE)
        row = {
            "index": i,
            "job": job,
            "cold": True,
            "result": result,
            "seconds": round(time.monotonic() - t, 4),
        }
        file = folder / "calls" / f"{i:03}.json"
        tmp = folder / "inflight.tmp"
        tmp.write_text(json.dumps(row, indent=2) + "\n")
        require(not file.exists(), "Existing completion")
        tmp.rename(file)
        validate(row, i, job)
        print(f"{i}/96 {row['seconds']}s", flush=True)
    read(folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["run", "verify"])
    parser.add_argument("folder", type=Path)
    parser.add_argument("weights", type=Path, nargs="?")
    args = parser.parse_args()
    if args.command == "run":
        require(args.weights is not None, "Provide weights folder")
        run(args.folder, args.weights)
    else:
        for response in read(args.folder):
            print(json.dumps(response))
