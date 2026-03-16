"""CLI tool for verifying audit log hash chains."""

import argparse
import json
import sys
from contextlib import suppress
from pathlib import Path

from compliancemas.audit.logger import AuditLogger
from compliancemas.audit.replay import AuditReplayer


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify the integrity of a compliance audit log.")
    parser.add_argument("path", type=Path, help="Path to the JSONL audit file")
    parser.add_argument(
        "--verbose", action="store_true", help="Print per-entry verification results"
    )
    parser.add_argument(
        "--summary", action="store_true", help="Print summary counts by action and decision"
    )

    args = parser.parse_args()
    log_file: Path = args.path

    if not log_file.exists():
        print(f"Error: Audit log file not found at {log_file}")
        sys.exit(1)

    # Use a dummy DB path since we only want to read the JSONL file to verify the chain
    db_path = log_file.with_name(f"{log_file.stem}_verify.db")
    logger = AuditLogger(log_file, db_path)

    # We can use AuditReplayer to perform summary loading
    replayer = AuditReplayer()
    entries = replayer.load(log_file)

    if not entries:
        print("Empty audit log.")
        sys.exit(0)

    # Verification logic is somewhat duplicated from AuditLogger to provide verbose output
    chain_valid = True
    tampered_index = -1

    if args.verbose:
        print("Verifying chain...")

    prev_hash = "genesis"
    for i, entry in enumerate(entries):
        # We must recompute hashes precisely to check against stored hashes
        # This duplicates logic in AuditLogger to support --verbose cleanly
        entry_dict = json.loads(entry.model_dump_json())
        stored_prev = entry_dict.get("prev_hash")
        stored_curr = entry_dict.get("curr_hash")

        # Check prev hash linkage
        if stored_prev != prev_hash:
            if args.verbose:
                print(
                    f"[{i + 1}] TAMPERED - Prev hash mismatch (expected {prev_hash}, got {stored_prev})"
                )
            chain_valid = False
            tampered_index = i + 1
            break

        # Recompute current hash
        expected_curr = logger._compute_hash(entry)

        if stored_curr != expected_curr:
            if args.verbose:
                print(
                    f"[{i + 1}] TAMPERED - Curr hash mismatch (expected {expected_curr}, got {stored_curr})"
                )
            chain_valid = False
            tampered_index = i + 1
            break

        if args.verbose:
            print(f"[{i + 1}] OK - {entry.action} by {entry.actor} ({entry.op_id})")

        prev_hash = expected_curr

    print(f"Chain verified: {chain_valid}")

    if not chain_valid:
        print(f"Tampered at entry {tampered_index}")
        if db_path.exists():
            # Clean up dummy DB
            with suppress(OSError):
                db_path.unlink()
        sys.exit(1)

    print(f"Total entries: {len(entries)}")
    if entries:
        print(f"First entry: {entries[0].timestamp}")
        print(f"Last entry: {entries[-1].timestamp}")

    if args.summary:
        summary = replayer.summary(entries)
        print("\nSummary Counts:")
        print("  Decisions:")
        for doc, count in summary.get("decisions", {}).items():
            print(f"    - {doc}: {count}")
        print("  Actions:")
        for doc, count in summary.get("actions", {}).items():
            print(f"    - {doc}: {count}")

    # Clean up dummy DB
    if db_path.exists():
        with suppress(OSError):
            db_path.unlink()
    sys.exit(0)


if __name__ == "__main__":
    main()
