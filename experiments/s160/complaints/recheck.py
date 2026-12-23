"""Post-hoc cold replay of both inputs for every observed keyword-filter switch."""

import argparse
import hashlib
import json
import random
from pathlib import Path

from .analysis import VALUES, check_call, load
from .design import CASES, read_prompt
from .run import GRAMMAR, MODEL, SEED, key, require


def selected(root):
    chosen = []
    for name, case in CASES.items():
        pair = []
        for op in VALUES:
            note = load(root / "writer" / f"{name}-{op}.json")["output"]
            messages = read_prompt(case, "redact", op, {op: note})
            entry = load(root / "reader" / f"{name}-{key(messages)}.json")
            check_call(entry, messages)
            pair.append((name, op, messages, entry["output"]))
        if pair[0][-1] != pair[1][-1]:
            chosen.extend(pair)
    random.Random(SEED + 2).shuffle(chosen)
    return chosen


def run(root, weights):
    import time

    import llama_cpp as lc

    require(lc.__version__ == "0.3.8", "Library mismatch")
    with weights.open("rb") as f:
        require(hashlib.file_digest(f, "sha256").hexdigest() == MODEL["reader"], "Model mismatch")
    folder = root / "redact_repeat"
    folder.mkdir(exist_ok=False)
    model = lc.Llama(
        model_path=str(weights),
        n_ctx=1024,
        n_threads=2,
        n_threads_batch=2,
        seed=SEED,
        verbose=False,
    )
    grammar = lc.LlamaGrammar.from_string(GRAMMAR, verbose=False)
    for i, (name, op, messages, _) in enumerate(selected(root), 1):
        model.reset()
        model._ctx.kv_cache_clear()
        start = time.monotonic()
        result = model.create_chat_completion(
            messages=[
                {"role": r, "content": v} for r, v in zip(("system", "user"), messages, strict=True)
            ],
            seed=SEED,
            temperature=0,
            repeat_penalty=1.0,
            grammar=grammar,
            max_tokens=8,
        )
        choice = result["choices"][0]
        entry = {
            "messages": messages,
            "output": choice["message"]["content"].strip(),
            "finish": choice["finish_reason"],
            "usage": result["usage"],
            "seconds": round(time.monotonic() - start, 4),
        }
        check_call(entry, messages)
        with (folder / f"{name}-{op}.json").open("x") as f:
            json.dump(entry, f, indent=2)
        print(i, flush=True)


def recount(root):
    folder = root / "redact_repeat"
    expected = set()
    records = {}
    for name, op, messages, original in selected(root):
        file = folder / f"{name}-{op}.json"
        expected.add(file.name)
        entry = load(file)
        check_call(entry, messages)
        pair = records.setdefault(name, {"case": name})
        pair[op + "_original"] = original
        pair[op + "_cold"] = entry["output"]
    require({p.name for p in folder.glob("*.json")} == expected, "Mismatched repeats")
    for pair in records.values():
        pair["repeated_both"] = all(pair[v + "_original"] == pair[v + "_cold"] for v in VALUES)
        pair["cold_flip"] = pair["work_cold"] != pair["ask_cold"]
    return list(records.values())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--weights", type=Path)
    args = p.parse_args()
    if args.weights:
        run(args.root, args.weights)
    print(json.dumps(recount(args.root), indent=2))
