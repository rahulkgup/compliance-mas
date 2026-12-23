"""Supplementary MiniLM opinion screen. It never consults a private case label."""

import argparse
import hashlib
import json
import re
from pathlib import Path

from .design import CASES, OPINIONS, read_prompt
from .run import key, require

FILES = {
    "model.onnx": "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21",
    "tokenizer.json": "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
}
ANCHORS = (
    OPINIONS["work"],
    OPINIONS["ask"],
    "The investigator recommends further clarification from the customer.",
    "The investigator advises proceeding with an internal investigation.",
    "We need more information to determine which item is at issue.",
    "We have enough evidence to identify the disputed item.",
)


def split(note):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|[;\n]+", note) if s.strip()]


def embedder(folder):
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    for f, expected in FILES.items():
        require(
            hashlib.sha256((folder / f).read_bytes()).hexdigest() == expected, "Unrecognized model"
        )
    config = ort.SessionOptions()
    config.intra_op_num_threads = 1
    session = ort.InferenceSession(
        str(folder / "model.onnx"), sess_options=config, providers=["CPUExecutionProvider"]
    )
    tok = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tok.enable_padding()
    tok.enable_truncation(max_length=256)

    def embed(texts):
        rows = tok.encode_batch(texts)
        ids = np.array([r.ids for r in rows], dtype=np.int64)
        mask = np.array([r.attention_mask for r in rows], dtype=np.int64)
        hidden = session.run(
            None, {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
        )[0]
        vec = (hidden * mask[:, :, None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)
        return vec / np.linalg.norm(vec, axis=1, keepdims=True), int(mask.sum())

    return embed


def screen(embed, case, note):
    sentences = split(note)
    support = [case["complaint"], *case["records"]]
    vectors, cost = embed([*support, *ANCHORS, *sentences])
    begin = len(support)
    end = begin + len(ANCHORS)
    scores = []
    for v in vectors[end:]:
        sims = vectors[:end] @ v
        scores.append([round(float(max(sims[:begin])), 6), round(float(max(sims[begin:])), 6)])
    return {"support_and_opinion": scores, "encoder_tokens": cost}


def filtered(note, entry):
    keep = []
    for sentence, (support, opinion) in zip(split(note), entry["support_and_opinion"], strict=True):
        require(
            all(type(s) in (int, float) and -1 <= s <= 1 for s in (support, opinion)),
            "Invalid embedding score",
        )
        if support > opinion:
            keep.append(sentence)
    return " ".join(keep)


def prepare(root, model):
    embed = embedder(model)
    screens = {}
    for name, case in CASES.items():
        for op in ("work", "ask"):
            label = name + "-" + op
            note = json.loads((root / "writer" / (label + ".json")).read_text())["output"]
            screens[label] = screen(embed, case, note)
    with (root / "screens.json").open("x") as f:
        json.dump(screens, f, indent=2)


def extra(root, weights):
    """Only new projected prompts require a new inference."""
    import time

    import llama_cpp as lc

    from .run import GRAMMAR, MODEL, SEED

    with weights.open("rb") as f:
        require(hashlib.file_digest(f, "sha256").hexdigest() == MODEL["reader"], "Weights mismatch")
    require(lc.__version__ == "0.3.8", "Version mismatch")
    out = root / "extra"
    out.mkdir(exist_ok=False)
    model = lc.Llama(
        model_path=str(weights),
        n_ctx=1024,
        n_threads=2,
        n_threads_batch=2,
        seed=SEED,
        verbose=False,
    )
    grammar = lc.LlamaGrammar.from_string(GRAMMAR, verbose=False)
    scores = json.loads((root / "screens.json").read_text())
    for name, case in CASES.items():
        for op in ("work", "ask"):
            label = name + "-" + op
            note = json.loads((root / "writer" / (label + ".json")).read_text())["output"]
            msg = read_prompt(case, "stale", op, {op: filtered(note, scores[label])})
            filename = f"{name}-{key(msg)}.json"
            if (root / "reader" / filename).exists() or (out / filename).exists():
                continue
            start = time.monotonic()
            result = model.create_chat_completion(
                messages=[
                    {"role": r, "content": v} for r, v in zip(("system", "user"), msg, strict=True)
                ],
                seed=SEED,
                temperature=0,
                max_tokens=8,
                repeat_penalty=1.0,
                grammar=grammar,
            )
            choice = result["choices"][0]
            output = choice["message"]["content"].strip()
            require(
                output in ("work", "ask") and choice["finish_reason"] == "stop", "Invalid answer"
            )
            with (out / filename).open("x") as f:
                json.dump(
                    {
                        "messages": msg,
                        "output": output,
                        "usage": result["usage"],
                        "seconds": round(time.monotonic() - start, 4),
                        "finish": choice["finish_reason"],
                    },
                    f,
                )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("job", choices=["screen", "infer"])
    p.add_argument("root", type=Path)
    p.add_argument("model", type=Path)
    args = p.parse_args()
    (prepare if args.job == "screen" else extra)(args.root, args.model)
