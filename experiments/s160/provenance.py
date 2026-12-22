"""Check recorded model identity and usage without loading any inference engine."""

import hashlib
import json
import re


def runner_id(metadata):
    return hashlib.sha256(json.dumps(metadata, sort_keys=True).encode()).hexdigest()


def check_calls(metadata, calls, seed, *, legacy=False):
    """Catch mixed builds and fixture relabeling. These checks are not attestations."""
    from .agents import Fixture

    local = metadata.get("mode") == "local"
    if local:
        if not (
            metadata.get("real_agents") is True
            and metadata.get("seed") == seed
            and metadata.get("model") not in (None, "", "scripted")
            and re.fullmatch("[a-f0-9]{64}", metadata.get("sha256", ""))
            and metadata.get("llama_cpp_python")
            and metadata.get("temperature") == 0
            and metadata.get("context") == 2048
            and metadata.get("max_tokens") == 144
        ):
            raise ValueError("Inconsistent local model metadata")
    elif metadata != Fixture.metadata or metadata["real_agents"] is not False:
        raise ValueError("Inconsistent fixture metadata")
    identity = runner_id(metadata)
    for call in calls:
        if legacy and "runner_id" in call:
            raise ValueError("Legacy format with v2 call fingerprints")
        if not legacy and call.get("runner_id") != identity:
            raise ValueError("Call and runner identity disagree")
        usage = call.get("usage")
        if local:
            if not (
                isinstance(usage, dict)
                and all(
                    type(usage.get(field)) is int and usage[field] > 0
                    for field in ("prompt_tokens", "completion_tokens", "total_tokens")
                )
                and usage["prompt_tokens"] + usage["completion_tokens"] == usage["total_tokens"]
                and usage["completion_tokens"] <= metadata["max_tokens"]
                and usage["total_tokens"] <= metadata["context"]
            ):
                raise ValueError("Invalid local inference usage")
        elif usage != {}:
            raise ValueError("Unexpected fixture usage")
    return local
