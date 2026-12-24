"""Model execution with immutable prefill snapshots, before any response is generated.
Only exact prompt tokens can be shared, never decoded answer tokens.
"""

import json
import os
import sys
from itertools import groupby
from pathlib import Path

from agent import STOPS, answer_prompt, digest, model


def common(rows):
    n = min(map(len, rows))
    return next((i for i in range(n) if len({r[i] for r in rows}) != 1), n)


def run(path, source, dest, *, reference=None):
    llm = model(path)
    tasks = json.loads(Path(source).read_text())
    assert len({t["id"] for t in tasks}) == len(tasks)
    assert len(tasks) in ((48, 84) if reference is None else (4,))
    references = tasks if reference is None else json.loads(Path(reference).read_text())
    prompts = {}
    batch = []
    for r in tasks:
        assert set(r) == {"id", "question", "texts"}
        p = answer_prompt(r["question"], r["texts"])
        toks = llm.tokenize(p.encode(), add_bos=llm._model.add_bos_token(), special=True)
        prompts[p] = toks
        batch.append((r["question"], p, r["id"]))
    # The shared prefill is derived from the prompt with no tool evidence.
    empty = [
        llm.tokenize(
            answer_prompt(q, []).encode(), add_bos=llm._model.add_bos_token(), special=True
        )
        for q in sorted({r["question"] for r in references})
    ]
    assert len(empty) == 12
    llm.reset()
    base = empty[0][: common(empty)]
    assert all(t[: len(base)] == base for t in prompts.values())
    llm.eval(base)
    base_state = llm.save_state()
    count = 0
    with Path(dest).open("x") as out:
        for _question, g in groupby(sorted(batch), key=lambda t: t[0]):
            group = list(g)
            seqs = [prompts[p] for q, p, i in group]
            # Identical prompts occur when an invalid plan returns no records.
            # The decoder still needs the last prompt token to start generation.
            n = min(common(seqs), min(map(len, seqs)) - 1)
            assert n >= len(base) and len(seqs) == (len(tasks) // 12 if reference is None else 2)
            llm.load_state(base_state)
            if n > len(base):
                llm.eval(seqs[0][len(base) : n])
            shared = llm.save_state()
            for p, records in groupby(group, key=lambda t: t[1]):
                tail = prompts[p][n:-1]
                llm.load_state(shared)
                if tail:
                    llm.eval(tail)
                state = llm.save_state()
                assert state.n_tokens == len(prompts[p]) - 1
                for _, _, oid in records:
                    count += 1
                    llm.load_state(state)
                    assert llm.input_ids[: llm.n_tokens].tolist() == prompts[p][:-1]
                    result = llm(
                        p,
                        max_tokens=40,
                        temperature=0.0,
                        stop=STOPS,
                        seed=714,
                    )
                    assert result["usage"]["prompt_tokens"] == len(prompts[p])
                    assert llm.input_ids[: len(prompts[p])].tolist() == prompts[p]
                    y = result["choices"][0]
                    row = {
                        "id": oid,
                        "prompt_sha": digest(p),
                        "raw": y["text"],
                        "finish": y["finish_reason"],
                        "tokens": result["usage"],
                    }
                    print(json.dumps(row), file=out, flush=True)
                    os.fsync(out.fileno())
                    print("answer", count, len(batch), flush=True)


if __name__ == "__main__":
    run(*sys.argv[1:])
