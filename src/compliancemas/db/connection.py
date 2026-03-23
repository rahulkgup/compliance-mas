"""SQLite connection helpers."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote

from .schema import ALL_SCHEMA_STATEMENTS


def _configure_connection(connection: sqlite3.Connection) -> None:
    """Apply default pragmas."""
    connection.execute("PRAGMA foreign_keys = ON;")
    connection.execute("PRAGMA journal_mode = WAL;")
    connection.execute("PRAGMA synchronous = NORMAL;")


def is_in_memory_db(db_path: str | Path) -> bool:
    """Return True when db_path targets SQLite in-memory storage."""
    db_path_str = str(db_path)
    return db_path_str == ":memory:" or (
        db_path_str.startswith("file:") and "mode=memory" in db_path_str
    )


def _uses_sqlite_uri(db_path: str | Path) -> bool:
    """Return True when db_path should be opened with SQLite URI semantics."""
    return str(db_path).startswith("file:")


def connect_sqlite(db_path: str | Path) -> sqlite3.Connection:
    """Open a SQLite connection that supports both file paths and URI databases."""
    return sqlite3.connect(str(db_path), uri=_uses_sqlite_uri(db_path))


def build_shared_memory_uri(name: str) -> str:
    """Build a named shared in-memory SQLite URI."""
    encoded_name = quote(name, safe="")
    return f"file:{encoded_name}?mode=memory&cache=shared"


def init_db(db_path: str | Path = "memory.db") -> sqlite3.Connection:
    """Create tables and return an open SQLite connection."""
    db_path_str = str(db_path)

    if not is_in_memory_db(db_path) and not _uses_sqlite_uri(db_path):
        resolved = Path(db_path_str)
        resolved.parent.mkdir(parents=True, exist_ok=True)

    connection = connect_sqlite(db_path)
    connection.row_factory = sqlite3.Row
    _configure_connection(connection)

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
