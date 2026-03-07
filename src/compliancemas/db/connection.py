"""SQLite connection helpers."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from .schema import ALL_SCHEMA_STATEMENTS


def _configure_connection(connection: sqlite3.Connection) -> None:
    """Apply default pragmas."""
    connection.execute("PRAGMA foreign_keys = ON;")
    connection.execute("PRAGMA journal_mode = WAL;")
    connection.execute("PRAGMA synchronous = NORMAL;")


def init_db(db_path: str | Path = "memory.db") -> sqlite3.Connection:
    """Create tables and return an open SQLite connection."""
    db_path_str = str(db_path)

    if db_path_str != ":memory:":
        resolved = Path(db_path_str)
        resolved.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(db_path_str)
    connection.row_factory = sqlite3.Row
    _configure_connection(connection)

    with connection:
        for statement in ALL_SCHEMA_STATEMENTS:
            connection.execute(statement)

    return connection


@contextmanager
def get_connection(db_path: Path) -> Iterator[sqlite3.Connection]:
    """
    Create and return a SQLite connection for the given database path.
    The connection is closed when exiting the context manager.
    """
    conn = sqlite3.connect(db_path)
    try:
        yield conn
    finally:
        conn.close()
