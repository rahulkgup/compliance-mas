# /check — Run All CI Checks Locally

Run the full CI suite in the same order as GitHub Actions: lint → typecheck → tests → scenario validation.

## Steps

1. **Lint** — check code style with ruff:
   ```
   uv run ruff check src/ tests/ bench/
   ```
   If there are fixable violations, ask the user whether to auto-fix with `uv run ruff check --fix`.

2. **Format check** — verify ruff formatting:
   ```
   uv run ruff format --check src/ tests/ bench/
   ```
   If formatting diffs are found, offer to apply with `uv run ruff format src/ tests/ bench/`.

3. **Type check** — run mypy in strict mode:
   ```
   uv run mypy src/
   ```
   Report all type errors with file and line number.

4. **Tests** — run the full pytest suite with coverage:
   ```
   uv run pytest --cov=src/compliancemas --cov-report=term-missing -q
   ```

5. **Scenario validation** — validate all benchmark scenarios:
   ```
   uv run python -m bench.validator bench/scenarios/ --verbose
   ```

## After Running

- Print a summary table: each step → PASS / FAIL
- If any step fails, highlight the errors and suggest the fix
- All five steps must pass before code can be merged to main

## Optional Argument

If `$ARGUMENTS` is provided, scope the test run to that path:
```
uv run pytest $ARGUMENTS -v
```
Example: `/check tests/test_compliance/` runs only compliance tests.
