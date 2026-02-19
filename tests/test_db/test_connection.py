"""Tests for SQLite initialization."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from compliancemas.db import init_db

REQUIRED_TABLES = {"private_memory", "shared_memory", "user_memory_map"}


def _fetch_table_names(connection: sqlite3.Connection) -> set[str]:
    rows = connection.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
    return {str(row[0]) for row in rows}


class TestInitDb:
    """Database initialization behavior."""

    def test_init_db_creates_required_tables(self, temp_dir: Path) -> None:
        db_path = temp_dir / "test.db"
        connection = init_db(db_path)
        try:
            table_names = _fetch_table_names(connection)
        finally:
            connection.close()

        assert db_path.exists()
        assert REQUIRED_TABLES.issubset(table_names)

    def test_init_db_is_idempotent(self, temp_dir: Path) -> None:
        db_path = temp_dir / "repeatable.db"

        first_connection = init_db(db_path)
        first_connection.close()

        second_connection = init_db(db_path)
        try:
            table_names = _fetch_table_names(second_connection)
        finally:
            second_connection.close()

        assert REQUIRED_TABLES.issubset(table_names)
