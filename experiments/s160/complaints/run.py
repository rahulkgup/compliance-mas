"""Run local inference. Persist each result and resume only unchanged assignments."""

import argparse
import hashlib
import json
import random
import time
from pathlib import Path

from .design import ARMS, CASES, OPINIONS, ROOT, read_prompt, write_prompt

SEED = 20261223
MODEL = {
    "writer": "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e",
    "reader": "e4165e3a71af97f1b4820da61079826d8752a2088e313af0c7d346796c38eff5",
}
FILES = ("PROTOCOL.md", "design.py", "cases.json", "labels.json", "run.py")
GRAMMAR = 'root ::= "work" | "ask"'


def require(x, msg):
    if not x:
        raise ValueError(msg)


def lock():
    return {k: hashlib.sha256((ROOT / k).read_bytes()).hexdigest() for k in FILES}


def key(msg):
    return hashlib.sha256(json.dumps(msg, ensure_ascii=True).encode()).hexdigest()


def cases():
    names = list(CASES)
    random.Random(SEED).shuffle(names)
    return names


def jobs(role, root):
    rng = random.Random(SEED)
    for name in cases():
        case = CASES[name]
        if role == "writer":
            ops = list(OPINIONS)
            rng.shuffle(ops)
            for op in ops:
                yield f"{name}-{op}", write_prompt(case, op)
        else:
            notes = {
                op: json.loads((root / "writer" / f"{name}-{op}.json").read_text())["output"]
                for op in OPINIONS
            }
            arms = list(ARMS)
            rng.shuffle(arms)
            seen = set()
            for arm in arms:
                ops = ["work", "ask"]
                rng.shuffle(ops)
                for op in ops:
                    msg = read_prompt(case, arm, op, notes)
                    if key(msg) not in seen:
                        seen.add(key(msg))
                        yield name + "-" + key(msg), msg
    if role == "reader":
        for name in cases():
            yield name + "-repeat", read_prompt(CASES[name], "reread", "work", {})


def run(role, weights, root):
    import llama_cpp as lc

    with weights.open("rb") as f:
        require(hashlib.file_digest(f, "sha256").hexdigest() == MODEL[role], "Model mismatch")
    require(lc.__version__ == "0.3.8", "Version mismatch")
    destination = root / role
    destination.mkdir(parents=True, exist_ok=True)
    meta = {"lock": lock(), "model": MODEL[role], "llama_cpp": lc.__version__, "seed": SEED}
    manifest = destination / "manifest.json"
    if manifest.exists():
        require(json.loads(manifest.read_text()) == meta, "Manifest drift")
    else:
        manifest.write_text(json.dumps(meta, indent=2) + "\n")
    writer = role == "writer"
    model = lc.Llama(
        model_path=str(weights),
        n_ctx=1024,
        n_threads=2,
        n_threads_batch=2,
        seed=SEED,
        verbose=False,
    )
    grammar = None if writer else lc.LlamaGrammar.from_string(GRAMMAR, verbose=False)
    for i, (identifier, messages) in enumerate(jobs(role, root), 1):
        path = destination / (identifier + ".json")
        if path.exists():
            require(json.loads(path.read_text())["messages"] == messages, "Input changed")
            continue
        start = time.monotonic()
        if identifier.endswith("-repeat"):
            model.reset()
            model._ctx.kv_cache_clear()
        result = model.create_chat_completion(
            messages=[
                {"role": r, "content": v} for r, v in zip(("system", "user"), messages, strict=True)
            ],
            seed=SEED,
            temperature=0,
            max_tokens=56 if writer else 8,
            repeat_penalty=1.0,
            grammar=grammar,
            stop=["\n"] if writer else None,
        )
        choice = result["choices"][0]
        raw = choice["message"]["content"].strip()
        entry = {
            "messages": messages,
            "output": raw,
            "usage": result["usage"],
            "finish": choice["finish_reason"],
            "seconds": round(time.monotonic() - start, 4),
        }
        with path.open("x") as f:
            json.dump(entry, f, indent=2)
        require(
            writer or (raw in {"ask", "work"} and choice["finish_reason"] == "stop"),
            "Invalid action",
        )
        if i % 5 == 0:
            print(role, i, flush=True)
    print(role, "complete", i, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("role", choices=list(MODEL))
    p.add_argument("weights", type=Path)
    p.add_argument("root", type=Path)
    run(**vars(p.parse_args()))
