"""SQLite connection helpers."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from .schema import ALL_SCHEMA_STATEMENTS


def uses_sqlite_uri(db_path: str | Path) -> bool:
    """Return True when the SQLite path should be opened with ``uri=True``."""
    return str(db_path).startswith("file:")


def is_in_memory_db(db_path: str | Path) -> bool:
    """Return True for SQLite in-memory databases, including shared-cache URIs."""
    db_path_str = str(db_path)
    return db_path_str == ":memory:" or (
        uses_sqlite_uri(db_path) and "mode=memory" in db_path_str
    )


def _configure_connection(connection: sqlite3.Connection) -> None:
    """Apply default pragmas."""
    connection.execute("PRAGMA foreign_keys = ON;")
    connection.execute("PRAGMA journal_mode = WAL;")
    connection.execute("PRAGMA synchronous = NORMAL;")


def connect_sqlite(db_path: str | Path) -> sqlite3.Connection:
    """Open a SQLite connection with repository defaults applied."""
    connection = sqlite3.connect(str(db_path), uri=uses_sqlite_uri(db_path))
    _configure_connection(connection)
    return connection


def init_db(db_path: str | Path = "memory.db") -> sqlite3.Connection:
    """Create tables and return an open SQLite connection."""
    db_path_str = str(db_path)

    if not is_in_memory_db(db_path) and not uses_sqlite_uri(db_path):
        resolved = Path(db_path_str)
        resolved.parent.mkdir(parents=True, exist_ok=True)

    connection = connect_sqlite(db_path_str)
    connection.row_factory = sqlite3.Row

    with connection:
        for statement in ALL_SCHEMA_STATEMENTS:
            connection.execute(statement)

    return connection


@contextmanager
def get_connection(db_path: str | Path) -> Iterator[sqlite3.Connection]:
    """
    Create and return a SQLite connection for the given database path.
    The connection is closed when exiting the context manager.
    """
    conn = connect_sqlite(db_path)
    try:
        yield conn
    finally:
        conn.close()
