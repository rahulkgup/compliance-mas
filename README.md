# compliance-mas
A compliance-aware memory system for multi-agent LLM applications

## Adding local files

Use the helper script to copy local files or directories into the repo
while preserving their directory structure.

```bash
python scripts/add_local_files.py /path/to/file /path/to/dir
```

By default, directories are copied under `data/local/<dir-name>/...` and
single files are copied into `data/local/`. Use `--include` and `--exclude`
to filter by glob pattern, and `--dry-run` to preview the planned copies.
