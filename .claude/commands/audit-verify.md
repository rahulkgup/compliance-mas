# /audit-verify — Verify Audit Chain Integrity

Verify the tamper-evident hash chain in an audit log produced by an experiment run.

## Argument

`$ARGUMENTS` should be the path to a run output directory (e.g. `runs/run_001/`) or a specific `audit.jsonl` file.

If no argument is given, look for the most recently modified `audit.jsonl` under `runs/`.

## Steps

### 1. Locate the audit files

- If a directory was given, find `audit.jsonl` and `audit.db` inside it
- If a `.jsonl` file was given, use it directly (look for `audit.db` alongside it)
- Print the resolved paths

### 2. Verify the hash chain programmatically

Write and run a short Python snippet using the `AuditLogger`:

```python
from pathlib import Path
from compliancemas.audit.logger import AuditLogger

logger = AuditLogger(file_path=Path("<audit.jsonl>"), db_path=Path("<audit.db>"))
ok = logger.verify()
entries = logger.read_entries()
print(f"Chain valid: {ok}")
print(f"Total entries: {len(entries)}")
```

Run with: `uv run python -c "<snippet>"`

### 3. Print a summary

Show:
- **Chain valid**: Yes / No (with a clear error if No)
- **Total entries**: count
- **Decision breakdown**: count by decision (allowed / blocked / redacted) using `logger.count_by_decision()`
- **Operations breakdown**: count by action (store / retrieve / share / delete / search / forget)
- **Actors**: unique `actor` values and their entry counts

### 4. On failure

If `verify()` returns `False`:
- Read all entries with `logger.read_entries()`
- Walk the chain manually to find the first entry where `curr_hash` doesn't match
- Report the tampered entry's `line_number`, `op_id`, `actor`, and `action`
- Warn the user that the audit log may have been tampered with

### 5. Optional: Filter by actor

If `$ARGUMENTS` contains `--actor <agent_id>`, also show all entries for that actor:
```python
actor_entries = logger.get_by_actor("<agent_id>")
```
