"""Scenario validator for ComplianceMAS benchmark."""

import json
import sys
from pathlib import Path

from pydantic import ValidationError
from rich.console import Console

from .schema import Scenario

console = Console()


def cross_ref_checks(data: dict, scenario_id: str) -> None:
    """Raise ValueError with a clear message if cross-reference checks fail."""
    agents = data.get("agents", [])
    operations = data.get("operations", [])
    regulations = data.get("regulations", [])

    agent_ids = {a.get("agent_id") for a in agents if isinstance(a, dict)}

    # Allowed sets
    valid_regs = {f"R{n:02d}" for n in range(1, 16)}  # R01..R15
    valid_expected = {"allowed", "blocked", "redacted"}
    valid_ops = {"store", "retrieve", "share", "delete", "forget", "export", "search"}
    valid_failure_modes = {
        m.value for m in __import__("bench.schema", fromlist=["FailureMode"]).FailureMode
    }

    # 1) regulations must be R01..R15
    for r in regulations:
        if r not in valid_regs:
            raise ValueError(f"Invalid regulations '{r}'. Must be one of R01..R15 (regulations)")

    # 2) operation.agent_id must exist in agents list
    for op in operations:
        if not isinstance(op, dict):
            continue
        step = op.get("step")
        op_agent = op.get("agent_id")
        if op_agent not in agent_ids:
            raise ValueError(
                f"Operation step {step} references agent_id '{op_agent}' not defined in agents list "
                f"(operations.step={step}.agent_id)"
            )

    # 3) steps must be sequential 1..N (no gaps/duplicates)
    steps = [op.get("step") for op in operations if isinstance(op, dict)]
    steps = [s for s in steps if isinstance(s, int)]
    if steps:
        expected = list(range(1, len(steps) + 1))
        if sorted(steps) != expected:
            raise ValueError(
                f"Step sequence invalid. Expected {expected} but got {sorted(steps)} (operations.step)"
            )

    # 4) expected_decision must be allowed/blocked/redacted
    for op in operations:
        if not isinstance(op, dict):
            continue
        step = op.get("step")
        ed = op.get("expected_decision")
        if ed not in valid_expected:
            raise ValueError(
                f"ERROR [{scenario_id}]: Operation step {step} has invalid expected_decision '{ed}'. "
                f"Must be one of: {valid_expected} (operations.step={step}.expected_decision)"
            )

    # 5) operation must be store/retrieve/share/delete/forget
    for op in operations:
        if not isinstance(op, dict):
            continue
        step = op.get("step")
        op_name = op.get("operation")
        if op_name not in valid_ops:
            raise ValueError(
                f"Invalid operation '{op_name}' at step {step}. Must be store/retrieve/share/delete/forget/search/export "
                f"(operations.step={step}.operation)"
            )
    # 6) failure_mode must be valid if present
    failure_mode = data.get("failure_mode")
    if failure_mode is not None and failure_mode not in valid_failure_modes:
        raise ValueError(
            f"ERROR [{scenario_id}]: Invalid failure_mode '{failure_mode}'. "
            f"Must be one of {sorted(valid_failure_modes)}"
        )


def validate_scenario(path: Path) -> tuple[bool, str | None]:
    """
    Validate a single scenario file.

    Returns:
        (is_valid, error_message)
    """
    scenario_id = path.stem  # fallback if JSON is broken

    try:
        with path.open(encoding="utf-8") as f:
            data = json.load(f)

        scenario_id = data.get("scenario_id", scenario_id)

        # Schema validation (includes enum checks for category/domain if your schema defines them)
        Scenario(**data)

        # Cross-reference checks (Week 2 - C2)
        cross_ref_checks(data, scenario_id)

        return True, None

    except json.JSONDecodeError as e:
        return False, f"ERROR [{scenario_id}]: Invalid JSON: {e}"

    except ValidationError as e:
        # Make it shorter + readable
        first = e.errors()[0]
        loc = ".".join(str(x) for x in first.get("loc", []))
        msg = first.get("msg", str(e))
        return False, f"ERROR [{scenario_id}]: Validation error at '{loc}': {msg}"

    except Exception as e:
        return False, str(e)


def validate_directory(directory: Path, verbose: bool = False) -> tuple[int, int]:
    """Validate all scenario JSON files in a directory (recursively)."""
    valid = 0
    errors = 0

    json_files = sorted(directory.rglob("*.json"))

    if verbose:
        console.print(f"[blue]Found {len(json_files)} JSON files[/blue]\n")

    for path in json_files:
        if verbose:
            console.print(f"[cyan]Loading {path.relative_to(directory)}[/cyan]")

        ok, err = validate_scenario(path)

        if ok:
            valid += 1
            if verbose:
                console.print(f"[green]✓[/green] {path.relative_to(directory)}")
        else:
            errors += 1
            # Print exactly like acceptance criteria style
            console.print(f"[red]✗ {path.relative_to(directory)}: {err}[/red]")

        if verbose:
            console.print("")

    return valid, errors


def main() -> None:
    if len(sys.argv) < 2:
        console.print("[red]Usage: python -m bench.validator <scenario_dir> [--verbose][/red]")
        sys.exit(1)

    directory = Path(sys.argv[1])
    verbose = "--verbose" in sys.argv

    if not directory.exists():
        console.print(f"[red]Directory not found: {directory}[/red]")
        sys.exit(1)

    console.print(f"[bold]Validating scenarios in {directory}[/bold]\n")

    valid, errors = validate_directory(directory, verbose=verbose)

    console.print(f"\n[bold]Results:[/bold] {valid} valid, {errors} errors")
    sys.exit(1 if errors > 0 else 0)


if __name__ == "__main__":
    main()
