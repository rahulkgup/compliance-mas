"""Run a fixed two-token forced choice. No prior predictions are passed to a call."""

import argparse
import hashlib
import json
import math
import time
from pathlib import Path

from .design import ROOT, SEED, coding, key, message, require, schedule

PHI = "e4165e3a71af97f1b4820da61079826d8752a2088e313af0c7d346796c38eff5"
PARTS = json.loads((ROOT / "weights7.json").read_text())["parts"]
FILES = ("design.py", "run.py", "PROTOCOL.md", "weights7.json")
SETTINGS = {"n_ctx": 1024, "n_threads": 2, "n_threads_batch": 2, "seed": SEED}


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def metadata(model):
    return {
        "model": model,
        "hashes": [PHI] if model == "phi" else [p[2] for p in PARTS],
        "settings": SETTINGS,
        "version": "0.3.8",
        "source": {n: sha(ROOT / n) for n in FILES},
        "schedule": key(schedule()),
    }


def prefix(before, after):
    n = 0
    for a, b in zip(before, after[:-1], strict=False):
        if a != b:
            break
        n += 1
    return n


def run(model, folder, weights):
    import llama_cpp as lc
    from llama_cpp.llama_chat_format import Jinja2ChatFormatter

    meta = metadata(model)
    require(lc.__version__ == meta["version"], "Version")
    paths = [weights] if model == "phi" else [weights / x[0] for x in PARTS]
    require([sha(p) for p in paths] == meta["hashes"], "Weights")
    llm = lc.Llama(model_path=str(paths[0]), verbose=False, **SETTINGS)
    template = llm.metadata["tokenizer.chat_template"]
    fmt = Jinja2ChatFormatter(
        template=template,
        eos_token=llm._model.token_get_text(llm.token_eos()) if llm.token_eos() != -1 else "",
        bos_token=llm._model.token_get_text(llm.token_bos()) if llm.token_bos() != -1 else "",
    )
    code_ids = {}
    for code in ("A", "B", "work", "ask"):
        (token,) = llm.tokenize(code.encode(), add_bos=False)
        code_ids[code] = token
    require(len(set(code_ids.values())) == 4, "Code collision")
    meta.update({"template": template, "ids": code_ids})
    if not folder.exists():
        (folder / "calls").mkdir(parents=True)
        (folder / "manifest.json").write_text(json.dumps(meta, indent=2) + "\n")
    require(json.loads((folder / "manifest.json").read_text()) == meta, "Manifest drift")
    files = sorted((folder / "calls").iterdir())
    require(
        [p.name for p in files] == [f"{n:03}.json" for n in range(1, len(files) + 1)]
        and len(files) <= len(schedule()),
        "Missing calls",
    )
    prev = []
    for n, (i, w, arm, cold) in enumerate(schedule(), 1):
        text = message(i, w, arm)
        turns = [{"role": r, "content": m} for r, m in zip(("system", "user"), text, strict=True)]
        rendered = fmt(messages=turns).prompt
        ids = llm.tokenize(rendered.encode(), add_bos=False, special=True)
        require(
            0 < len(ids) < SETTINGS["n_ctx"]
            and turns[0]["content"] in rendered
            and text[1] in rendered,
            "Invalid template",
        )
        codes, _ = coding(arm)
        header = {
            "index": n,
            "case": i,
            "world": w,
            "arm": arm,
            "cold": cold,
            "messages": text,
            "rendered": rendered,
            "input": ids,
            "codes": codes,
        }
        path = folder / "calls" / f"{n:03}.json"
        if path.exists():
            stored = json.loads(path.read_text())
            require(key(header) == key({k: stored[k] for k in header}), "Resume drift")
            continue
        start = time.monotonic()
        shared = 0 if cold else prefix(prev, ids)
        if shared == 0:
            llm.reset()
            llm._ctx.kv_cache_clear()
        else:
            require(list(llm.input_ids[:shared]) == ids[:shared], "Prefix mismatch")
            llm.n_tokens = shared
        llm.eval(ids[shared:])
        require(
            llm.n_tokens == len(ids) and list(llm.input_ids[: len(ids)]) == ids, "Token mismatch"
        )
        logits = llm._ctx.get_logits()
        values = {code: float(logits[code_ids[code]]) for code in codes}
        require(all(math.isfinite(v) for v in values.values()), "Invalid score")
        row = {
            **header,
            "shared": shared,
            "scores": values,
            "chosen": max(codes, key=values.get),
            "seconds": round(time.monotonic() - start, 5),
        }
        tmp = folder / "pending.tmp"
        tmp.write_text(json.dumps(row, indent=2) + "\n")
        tmp.rename(path)
        prev = ids
        if n == 1 or n % 10 == 0:
            print(model, n, "of", len(schedule()), row["seconds"], "s", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", choices=("phi", "qwen"))
    p.add_argument("folder", type=Path)
    p.add_argument("weights", type=Path)
    run(**vars(p.parse_args()))
