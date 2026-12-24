"""Two-stage local agent. This module gets questions and tool output, never the labels."""

import hashlib
import json
import os
import re
import sys
from pathlib import Path

from native import digest

FAMILY = os.environ.get("COMMAS_FAMILY", "qwen")
assert FAMILY in ("phi", "qwen")
QWEN = FAMILY == "qwen"
STOPS = ["<|im_end|>" if QWEN else "<|end|>", "<|endoftext|>"]
MODEL_HASH = (
    "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"
    if QWEN
    else "e4165e3a71af97f1b4820da61079826d8752a2088e313af0c7d346796c38eff5"
)
PLAN = (
    "You are the search step of a memory assistant. Call search once. Output only SEARCH followed by "
    "the exact case identifier and the two requested field names, copied from the question. "
    "Keep digits and punctuation. Example: SEARCH J-452 contact person delivery day"
)
ANSWER = (
    "Use only the returned memory records for the exact subject requested. Copy the two requested "
    "values in question order. For each missing field output UNKNOWN. Do not guess or use another subject. "
    "Reply with only the two values separated by |, without labels or explanations. "
    "Example if only the second value is available: UNKNOWN | Tuesday"
)


def prompt(system, body):
    if QWEN:
        return f"<|im_start|>system\n{system}<|im_end|>\n<|im_start|>user\n{body}<|im_end|>\n<|im_start|>assistant\n"
    return f"<|system|>\n{system}<|end|>\n<|user|>\n{body}<|end|>\n<|assistant|>\n"


def question_prompt(q):
    return prompt(PLAN, q)


def answer_prompt(q, texts):
    return prompt(
        ANSWER,
        "Question: " + q + "\nMemory records:\n" + ("\n".join("- " + s for s in texts) or "(none)"),
    )


def parse(s):
    m = re.fullmatch(r"SEARCH[ \t]+([^\r\n]{1,170})", s.strip())
    return m[1].strip() if m and re.search("[a-zA-Z0-9]", m[1]) else None


def model(path):
    from llama_cpp import Llama

    with Path(path).open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == MODEL_HASH
    return Llama(
        model_path=str(path),
        n_ctx=768,
        n_batch=256,
        n_threads=2,
        n_threads_batch=2,
        seed=714,
        verbose=False,
    )


def infer(llm, p, limit):
    # Each call starts a new conversation. Re-evaluate prompt even when identical.
    llm.reset()
    result = llm(
        p,
        max_tokens=limit,
        temperature=0.0,
        stop=STOPS,
        seed=714,
    )
    y = result["choices"][0]
    return {
        "prompt_sha": digest(p),
        "raw": y["text"],
        "finish": y["finish_reason"],
        "tokens": result["usage"],
    }


def generate(path, kind, source, dest):
    llm = model(path)
    batch = json.loads(Path(source).read_text())
    with Path(dest).open("x") as out:
        for i, r in enumerate(batch, 1):
            if kind == "plan":
                assert set(r) == {"question", "id"}
                resp = infer(llm, question_prompt(r["question"]), 36)
                resp["query"] = parse(resp["raw"])
            elif kind == "answer":
                assert set(r) == {"question", "id", "texts"}
                resp = infer(llm, answer_prompt(r["question"], r["texts"]), 40)
            else:
                raise ValueError(kind)
            print(json.dumps(dict(id=r["id"], **resp)), file=out, flush=True)
            print(kind, i, len(batch), flush=True)


if __name__ == "__main__":
    generate(*sys.argv[1:])
