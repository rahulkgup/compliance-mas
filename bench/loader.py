# bench/loader.py
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import List

from bench.schema import Scenario

logger = logging.getLogger(__name__)


def load_scenario(path: Path) -> Scenario:
    """
    Load and validate a single scenario JSON file.
    Raises on file I/O or JSON decode errors.
    Raises on schema validation errors (Pydantic ValidationError).
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    return Scenario(**data)


def load_scenarios(directory: Path) -> List[Scenario]:
    """
    Recursively load scenarios from a directory.

    Rules:
    - Empty directory: return [], log warning
    - Non-JSON files: skip silently
    - JSON files that fail validation: log warning, skip, continue
    - Return scenarios sorted by scenario_id
    """
    if not directory.exists() or not directory.is_dir():
        logger.warning("Scenario directory not found or not a directory: %s", directory)
        return []

    json_files = sorted(directory.rglob("*.json"))
    if not json_files:
        logger.warning("No scenario JSON files found in directory: %s", directory)
        return []

    scenarios: List[Scenario] = []
    for path in json_files:
        # skip silently for any non-json (already filtered) + hidden weirdness
        if path.suffix.lower() != ".json":
            continue

        try:
            scenario = load_scenario(path)
            scenarios.append(scenario)
        except json.JSONDecodeError as e:
            logger.warning("Skipping invalid JSON file %s: %s", path, e)
            continue
        except Exception as e:
            # includes Pydantic validation errors
            logger.warning("Skipping invalid scenario %s: %s", path, e)
            continue

    scenarios.sort(key=lambda s: s.scenario_id)
    return scenarios