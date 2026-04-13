#!/usr/bin/env python3
"""Select a deterministic stratified subset of benchmark scenarios."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict, deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _load_scenarios_from_dir(scenario_dir: Path):
    from experiments.run import load_scenarios_from_dir

    return load_scenarios_from_dir(scenario_dir)


def _select_ids(scenario_dir: Path, target_count: int) -> list[str]:
    scenarios = _load_scenarios_from_dir(scenario_dir)
    buckets: dict[tuple[str, str], deque[str]] = defaultdict(deque)
    for scenario in scenarios:
        key = (scenario.category.value, scenario.domain.value)
        buckets[key].append(scenario.scenario_id)

    ordered_keys = sorted(buckets)
    selected: list[str] = []
    selected_set: set[str] = set()

    while len(selected) < target_count:
        advanced = False
        for key in ordered_keys:
            if not buckets[key]:
                continue
            scenario_id = buckets[key].popleft()
            if scenario_id in selected_set:
                continue
            selected.append(scenario_id)
            selected_set.add(scenario_id)
            advanced = True
            if len(selected) >= target_count:
                break
        if not advanced:
            break

    if len(selected) < target_count:
        for scenario in scenarios:
            if scenario.scenario_id in selected_set:
                continue
            selected.append(scenario.scenario_id)
            selected_set.add(scenario.scenario_id)
            if len(selected) >= target_count:
                break

    return selected


def main() -> None:
    parser = argparse.ArgumentParser(description="Select representative benchmark scenarios.")
    parser.add_argument(
        "--scenario-dir",
        type=Path,
        default=Path("bench/scenarios"),
        help="Scenario directory to sample from.",
    )
    parser.add_argument(
        "--target-count",
        type=int,
        default=60,
        help="Number of scenarios to select.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("runs/w8_external_selection"),
        help="Directory where selection artifacts should be written.",
    )
    args = parser.parse_args()

    selected_ids = _select_ids(args.scenario_dir, args.target_count)
    args.out_dir.mkdir(parents=True, exist_ok=True)

    scenarios = _load_scenarios_from_dir(args.scenario_dir)
    selected = [scenario for scenario in scenarios if scenario.scenario_id in set(selected_ids)]
    category_counts = Counter(s.category.value for s in selected)
    domain_counts = Counter(s.domain.value for s in selected)

    payload = {
        "target_count": args.target_count,
        "selected_count": len(selected_ids),
        "selected_scenario_ids": selected_ids,
        "category_counts": dict(sorted(category_counts.items())),
        "domain_counts": dict(sorted(domain_counts.items())),
    }
    (args.out_dir / "selected_scenarios.json").write_text(
        json.dumps(payload, indent=2),
        encoding="utf-8",
    )
    (args.out_dir / "selected_scenarios.txt").write_text(
        "\n".join(selected_ids) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
