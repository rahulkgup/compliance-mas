"""Scenario validator for ComplianceMAS benchmark."""

import json
import sys
from pathlib import Path

from pydantic import ValidationError
from rich.console import Console

from .schema import Scenario

console = Console()


def validate_scenario(path: Path) -> tuple[bool, str | None]:
    """Validate a single scenario file.

    Returns:
        Tuple of (is_valid, error_message)
    """
    try:
        with path.open(encoding="utf-8") as file:
            data = json.load(file)
        Scenario(**data)
        return True, None
    except json.JSONDecodeError as error:
        return False, f"Invalid JSON: {error}"
    except ValidationError as error:
        return False, f"Validation error: {error}"
    except OSError as error:
        return False, f"File read error: {error}"


def validate_directory(directory: Path) -> tuple[int, int]:
    """Validate all scenarios in a directory.

    Returns:
        Tuple of (valid_count, error_count)
    """
    valid = 0
    errors = 0

    for path in directory.rglob("*.json"):
        is_valid, error = validate_scenario(path)

        if is_valid:
            console.print(f"[green]✓[/green] {path.relative_to(directory)}")
            valid += 1
        else:
            console.print(f"[red]✗[/red] {path.relative_to(directory)}: {error}")
            errors += 1

    return valid, errors


def main() -> None:
    """CLI entry point for scenario validation."""
    if len(sys.argv) < 2:
        console.print("[red]Usage: python -m bench.validator <scenario_dir>[/red]")
        sys.exit(1)

    directory = Path(sys.argv[1])
    if not directory.exists() or not directory.is_dir():
        console.print(f"[red]Directory not found: {directory}[/red]")
        sys.exit(1)

    console.print(f"[bold]Validating scenarios in {directory}[/bold]\n")

    valid, errors = validate_directory(directory)

    console.print(f"\n[bold]Results:[/bold] {valid} valid, {errors} errors")

    if errors > 0:
        sys.exit(1)

    sys.exit(0)


if __name__ == "__main__":
    main()
