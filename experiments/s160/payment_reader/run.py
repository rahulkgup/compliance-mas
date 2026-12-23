"""Run one pinned CPU model into a new directory, with no retries or outcome selection."""

import argparse
import hashlib
import json
from pathlib import Path

from .design import GRAMMAR, SEED, evidence, prompt, schedule

ROOT = Path(__file__).parent
SETTINGS = {"n_threads": 2, "n_threads_batch": 2, "n_ctx": 512, "seed": SEED}
PHI = "e4165e3a71af97f1b4820da61079826d8752a2088e313af0c7d346796c38eff5"


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def weights_info(model):
    if model == "phi":
        return [("", PHI)]
    if model != "qwen":
        raise ValueError("Invalid model")
    parts = json.loads((ROOT / "weights7.json").read_text())["parts"]
    return [(name, digest) for name, _, digest in parts]


def metadata(model):
    return {
        "model": model,
        "hashes": [h for _, h in weights_info(model)],
        "settings": SETTINGS,
        "llama_cpp": "0.3.8",
        "temperature": 0,
        "max_tokens": 16,
        "source": {
            f: sha(ROOT / f) for f in ("run.py", "design.py", "PROTOCOL.md", "weights7.json")
        },
    }


def run(model, weights, out):
    import llama_cpp as lc
    from llama_cpp.llama_chat_format import Jinja2ChatFormatter

    info = metadata(model)
    paths = [weights / name if name else weights for name, _ in weights_info(model)]
    if lc.__version__ != info["llama_cpp"] or [sha(p) for p in paths] != info["hashes"]:
        raise ValueError("Unexpected model or runtime")
    llm = lc.Llama(model_path=str(paths[0]), verbose=False, **SETTINGS)
    fmt = Jinja2ChatFormatter(
        template=llm.metadata["tokenizer.chat_template"],
        eos_token=llm._model.token_get_text(llm.token_eos()) if llm.token_eos() != -1 else "",
        bos_token=llm._model.token_get_text(llm.token_bos()) if llm.token_bos() != -1 else "",
    )
    out.mkdir(parents=True)
    (out / "manifest.json").write_text(json.dumps(info, indent=2) + "\n")
    jobs = schedule()
    with (out / "calls.jsonl").open("x") as stream:
        for n, (i, w, v, a, cold) in enumerate(jobs, 1):
            msgs = prompt(evidence(i, w, v), a)
            rendered = fmt(messages=msgs).prompt
            ids = llm.tokenize(rendered.encode(), add_bos=False, special=True)
            if (
                not all(m["content"] in rendered for m in msgs)
                or len(ids) + info["max_tokens"] > SETTINGS["n_ctx"]
            ):
                raise ValueError("Bad template or context overflow")
            if cold:
                llm.reset()
                llm._ctx.kv_cache_clear()
            reply = llm.create_completion(
                prompt=ids,
                temperature=info["temperature"],
                max_tokens=info["max_tokens"],
                repeat_penalty=1.0,
                grammar=lc.LlamaGrammar.from_string(GRAMMAR[a], verbose=False),
            )
            choice = reply["choices"][0]
            row = {
                "index": n,
                "case": i,
                "world": w,
                "view": v,
                "arm": a,
                "cold": cold,
                "messages": msgs,
                "rendered": rendered,
                "tokens": ids,
                "answer": choice["text"],
                "finish": choice["finish_reason"],
                "usage": reply["usage"],
            }
            print(json.dumps(row), file=stream, flush=True)
            print(n, "/", len(jobs), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", choices=("phi", "qwen"))
    p.add_argument("weights", type=Path)
    p.add_argument("out", type=Path)
    run(**vars(p.parse_args()))
