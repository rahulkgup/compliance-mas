"""Post-hoc sensitivity check. Repeat each distinct negative control from a blank KV cache."""

import sys
from pathlib import Path

from .local import Reader
from .protocol import WORLDS, expected, save


def inputs():
    return [expected(w, "never") for w in WORLDS if w[-1] == "routine"]


def run(family, weights, path):
    reader = Reader(family, weights)
    for system, user in inputs():
        reader.engine.reset()
        reader.engine._ctx.kv_cache_clear()
        reader(system, user)
        print(family, len(reader.calls), flush=True)
    save(Path(path), {"model": reader.meta, "calls": reader.calls})


if __name__ == "__main__":
    run(*sys.argv[1:])
