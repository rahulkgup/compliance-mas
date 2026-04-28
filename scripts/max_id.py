import contextlib
import json
from pathlib import Path

files = sorted(Path("bench/scenarios").rglob("*.json"))
ids = []
for f in files:
    d = json.loads(f.read_text("utf-8"))
    sid = d.get("scenario_id", "s000")
    with contextlib.suppress(ValueError):
        ids.append(int(sid.replace("s", "")))
ids.sort()
print(f"Total: {len(ids)}")
print(f"Max ID: s{max(ids)}")
print(f"Last 5: {['s' + str(i) for i in ids[-5:]]}")
