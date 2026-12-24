import json
import sys
from pathlib import Path

from native import digest


def questions(cases):
    return sorted(
        [
            {"question": q, "id": digest(c["key"] + "-" + w)[:16]}
            for c in cases
            for w, q in c["questions"].items()
        ],
        key=lambda r: r["id"],
    )


if __name__ == "__main__":
    with Path(sys.argv[1]).open("x") as out:
        print(
            json.dumps(questions(json.loads(Path("cases.json").read_text())), indent=2),
            file=out,
        )
