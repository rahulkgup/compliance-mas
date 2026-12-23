"""Replay recorded actions only after an exact input match, with real access-control checks."""

import argparse
from contextlib import nullcontext
from pathlib import Path

from ..bflat import artifact
from .protocol import ARMS, require
from .verify import BLOCKS, block, native


def replay(root, redis, abm, sample):
    for stack, source in [("redis", nullcontext(redis)), ("flat", artifact(abm))]:
        with source as resource:
            for name, (store, _) in BLOCKS.items():
                if store != stack:
                    continue
                cases = block(root / name, name)
                if sample:
                    cases = cases[: len(ARMS)]
                    require({r[1] for r in cases} == set(ARMS), "Unbalanced replay")
                for world, arm, _, record in cases:
                    native(resource, stack, world, arm, record)
                print(name, len(cases), "replayed", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ["root", "redis", "abm"]:
        parser.add_argument(key, type=Path)
    parser.add_argument("--sample", action="store_true", help="First five branches per block")
    replay(**vars(parser.parse_args()))
