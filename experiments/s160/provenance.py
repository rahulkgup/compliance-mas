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


# The historical 7B manifest recorded only the first file. Both hashes were
# checked separately at run time and are pinned in D05-7B-weights.json.
_QWEN7 = (
    "dfce12e3862a5283ccfb88221b48480e58745165de856439950d0f22590580db",
    "539cf93f78e887edea1c04e2d7d8cdaca9d01dae9c9025bcb8accbe29df3d72a",
)
_SPLIT = re.compile(r"(.+)-(\d{5})-of-(\d{5})(\.gguf)", re.IGNORECASE)


def weight_identity(path):
    """Hash all parts of a llama.cpp split GGUF in the order loaded."""
    split = _SPLIT.fullmatch(path.name)
    parts = [path]
    if split:
        prefix, index, count, extension = split.groups()
        if index != "00001" or int(count) < 1:
            raise ValueError("Supply the first GGUF shard")
        parts = [
            path.with_name(f"{prefix}-{i:05d}-of-{count}{extension}")
            for i in range(1, int(count) + 1)
        ]
    hashes = []
    for part in parts:
        with part.open("rb") as f:
            hashes.append(hashlib.file_digest(f, "sha256").hexdigest())
    if hashes[0] == _QWEN7[0] and tuple(hashes) != _QWEN7:
        raise ValueError("Missing or mismatched pinned Qwen 7B shard")
    result = {"sha256": hashes[0]}
    if len(hashes) > 1:
        result["shard_sha256"] = hashes
    return result


def verify_weights(path, model):
    actual = weight_identity(path)
    shards = model.get("shard_sha256")
    if shards is None and model["sha256"] == _QWEN7[0]:
        shards = list(_QWEN7)
    if model["sha256"] != actual["sha256"] or shards != actual.get("shard_sha256"):
        raise ValueError("Model fingerprint mismatch")
