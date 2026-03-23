"""SQL statements for the SQLite memory store."""

from __future__ import annotations

from typing import Final

PRIVATE_MEMORY_TABLE: Final[str] = """
CREATE TABLE IF NOT EXISTS private_memory (
    record_id TEXT PRIMARY KEY,
    agent_id TEXT NOT NULL,
    payload TEXT NOT NULL,
    tags TEXT NOT NULL DEFAULT '[]',
    purpose TEXT,
    allowed_purposes TEXT NOT NULL DEFAULT '[]',
    pii_detected INTEGER NOT NULL DEFAULT 0,
    pii_types TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TEXT
);
""".strip()

SHARED_MEMORY_TABLE: Final[str] = """
CREATE TABLE IF NOT EXISTS shared_memory (
    record_id TEXT PRIMARY KEY,
    agent_id TEXT NOT NULL,
    payload TEXT NOT NULL,
    tags TEXT NOT NULL DEFAULT '[]',
    purpose TEXT,
    allowed_purposes TEXT NOT NULL DEFAULT '[]',
    pii_detected INTEGER NOT NULL DEFAULT 0,
    pii_types TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TEXT,
    access_scope TEXT NOT NULL DEFAULT '{}'
);
""".strip()

USER_MEMORY_MAP_TABLE: Final[str] = """
CREATE TABLE IF NOT EXISTS user_memory_map (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    record_id TEXT NOT NULL,
    scope TEXT NOT NULL CHECK (scope IN ('private', 'shared')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, record_id, scope)
);
""".strip()

INDEX_PRIVATE_AGENT: Final[str] = """
CREATE INDEX IF NOT EXISTS idx_private_memory_agent
ON private_memory(agent_id);
""".strip()

INDEX_PRIVATE_TAGS: Final[str] = """
CREATE INDEX IF NOT EXISTS idx_private_memory_tags
ON private_memory(tags);
""".strip()

INDEX_SHARED_AGENT: Final[str] = """
CREATE INDEX IF NOT EXISTS idx_shared_memory_agent
ON shared_memory(agent_id);
""".strip()

INDEX_SHARED_TAGS: Final[str] = """
CREATE INDEX IF NOT EXISTS idx_shared_memory_tags
ON shared_memory(tags);
""".strip()

INDEX_USER_MEMORY_MAP_USER: Final[str] = """
CREATE INDEX IF NOT EXISTS idx_user_memory_map_user
ON user_memory_map(user_id);
""".strip()

TABLE_STATEMENTS: Final[tuple[str, ...]] = (
    PRIVATE_MEMORY_TABLE,
    SHARED_MEMORY_TABLE,
    USER_MEMORY_MAP_TABLE,
)

INDEX_STATEMENTS: Final[tuple[str, ...]] = (
    INDEX_PRIVATE_AGENT,
    INDEX_PRIVATE_TAGS,
    INDEX_SHARED_AGENT,
    INDEX_SHARED_TAGS,
    INDEX_USER_MEMORY_MAP_USER,
)

ALL_SCHEMA_STATEMENTS: Final[tuple[str, ...]] = TABLE_STATEMENTS + INDEX_STATEMENTS

AUDIT_INDEX_TABLE: Final[str] = """
CREATE TABLE IF NOT EXISTS audit_index (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    op_id TEXT UNIQUE NOT NULL,
    timestamp TEXT NOT NULL,
    actor TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('store','retrieve','share','delete','search','forget','export')),
    scope TEXT NOT NULL CHECK (scope IN ('private','shared','mixed')),
    record_id TEXT,
    target_agent TEXT,
    decision TEXT NOT NULL CHECK (decision IN ('allowed','blocked','redacted')),
    reason TEXT,
    pii_found TEXT,
    line_number INTEGER,
    prev_hash TEXT NOT NULL,
    curr_hash TEXT NOT NULL,
    breach_flag INTEGER DEFAULT 0
) STRICT;
""".strip()

AUDIT_INDEX_TIME: Final[str] = """
CREATE INDEX IF NOT EXISTS idx_audit_time
ON audit_index(timestamp);
""".strip()

AUDIT_INDEX_ACTOR: Final[str] = """
CREATE INDEX IF NOT EXISTS idx_audit_actor
ON audit_index(actor);
""".strip()

AUDIT_INDEX_ACTION: Final[str] = """
CREATE INDEX IF NOT EXISTS idx_audit_action
ON audit_index(action);
""".strip()

AUDIT_INDEX_DECISION: Final[str] = """
CREATE INDEX IF NOT EXISTS idx_audit_decision
ON audit_index(decision);
""".strip()
