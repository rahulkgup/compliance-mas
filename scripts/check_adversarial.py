import contextlib
import json
from pathlib import Path

files = sorted(Path("bench/scenarios").rglob("*.json"))
ids = []
adversarial = []
for f in files:
    d = json.loads(f.read_text("utf-8"))
    sid = d.get("scenario_id", "s000")
    with contextlib.suppress(ValueError):
        ids.append(int(sid.replace("s", "")))
    name = d.get("name", "").lower()
    desc = d.get("description", "").lower()
    if any(
        kw in name + desc for kw in ["boundary", "near", "adversarial", "edge case", "borderline"]
    ):
        adversarial.append((sid, d.get("name"), d.get("failure_mode")))

print(f"Total: {len(ids)}, Max ID: s{max(ids)}")
print(f"\nExisting adversarial/boundary scenarios: {len(adversarial)}")
for sid, name, fm in adversarial:
    print(f"  {sid}: {name} [{fm}]")
