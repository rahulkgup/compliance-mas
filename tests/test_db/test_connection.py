"""Tests for SQLite initialization."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from compliancemas.db import init_db
from compliancemas.db.connection import build_shared_memory_uri, get_connection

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

    def test_shared_memory_uri_reuses_database_across_connections(self) -> None:
        db_uri = build_shared_memory_uri("test-shared-memory")
        anchor = init_db(db_uri)
        try:
            with get_connection(db_uri) as conn:
                conn.execute(
                    """
                    INSERT INTO user_memory_map (user_id, record_id, scope)
                    VALUES (?, ?, ?)
                    """,
                    ("u1", "r1", "private"),
                )
                conn.commit()

            with get_connection(db_uri) as conn:
                count = conn.execute("SELECT COUNT(*) FROM user_memory_map").fetchone()[0]

            assert count == 1
        finally:
            anchor.close()
