"""Post-hoc token feasibility for the original Phi reader, without generation."""

import argparse
import hashlib
import json
from collections import Counter
from itertools import combinations
from pathlib import Path

from .analysis import load
from .design import CASES, read_prompt
from .run import MODEL, key, require


def budget(root, tokenize):
    """Enumerate every ordered-by-file subset. Even a perfect selector pays for the prompt."""
    full = empty = shortest = shortest_nonempty = 0
    for name, case in CASES.items():
        messages = read_prompt(case, "reread", "work", {})
        prefix = messages[1].removesuffix(" ".join(case["records"]))
        costs = []
        for size in range(1, 4):
            for subset in combinations(case["records"], size):
                msg = [messages[0], prefix + " ".join(subset)]
                # Both allowed decisions are a single token with these weights.
                costs.append(tokenize(msg) + 1)
        none = tokenize(read_prompt(case, "drop", "work", {})) + 1
        for arm, expected in (("reread", costs[-1]), ("drop", none)):
            msg = read_prompt(case, arm, "work", {})
            record = load(root / "reader" / f"{name}-{key(msg)}.json")
            require(record["usage"]["total_tokens"] == expected, "Prompt token mismatch")
        shortest += min(none, *costs)
        shortest_nonempty += min(costs)
        full += costs[-1]
        empty += none
    return {
        "cases": len(CASES),
        "subsets": 8 * len(CASES),
        "full": full,
        "drop": empty,
        "minimum": shortest,
        "minimum_nonempty": shortest_nonempty,
        "maximum_saving": round(1 - shortest / full, 6),
        "maximum_nonempty_saving": round(1 - shortest_nonempty / full, 6),
        "can_save_quarter": 4 * shortest <= 3 * full,
    }


def audit(root, weights):
    import llama_cpp as lc

    require(lc.__version__ == "0.3.8", "Unexpected tokenizer version")
    with weights.open("rb") as f:
        require(hashlib.file_digest(f, "sha256").hexdigest() == MODEL["reader"], "Model mismatch")
    model = lc.Llama(model_path=str(weights), vocab_only=True, n_ctx=1024, verbose=False)
    require(all(len(model.tokenize(x, add_bos=False)) == 1 for x in (b"ask", b"work")), "Actions")

    def tokenize(messages):
        system, user = messages
        # Literal expansion of the frozen Phi-3.5 chat template for these two turns.
        text = f"<|system|>\n{system}<|end|>\n<|user|>\n{user}<|end|>\n<|assistant|>\n"
        return len(model.tokenize(text.encode(), add_bos=False, special=True))

    counts = Counter()
    for folder in ("reader", "extra", "redact_repeat"):
        for path in sorted((root / folder).glob("*.json")):
            if path.name == "manifest.json":
                continue
            call = load(path)
            require(tokenize(call["messages"]) == call["usage"]["prompt_tokens"], path.name)
            require(call["usage"]["completion_tokens"] == 1, "Unexpected decision cost")
            counts[folder] += 1
    return {"checked": dict(counts), **budget(root, tokenize)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("weights", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.root, args.weights), indent=2))
