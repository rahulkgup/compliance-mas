"""Top-level CLI entrypoint for installed ComplianceMAS package."""

from __future__ import annotations

import typer

from . import __version__

app = typer.Typer(help="ComplianceMAS CLI")


@app.command()
def version() -> None:
    """Print package version."""
    typer.echo(__version__)


if __name__ == "__main__":
    app()
