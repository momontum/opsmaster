"""SQLite persistence foundation for OpsMaster v2.9.

This module is intentionally isolated from the legacy UI until the migration
adapter is validated. It creates a dedicated, versioned database and never
rewrites the existing v2.8 database.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCHEMA_VERSION = 1

_MIGRATIONS: dict[int, str] = {
    1: r"""
    CREATE TABLE IF NOT EXISTS server_groups (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        parent_id INTEGER REFERENCES server_groups(id) ON DELETE SET NULL,
        description TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
    );
    CREATE TABLE IF NOT EXISTS servers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        host TEXT NOT NULL,
        port INTEGER NOT NULL DEFAULT 22 CHECK(port BETWEEN 1 AND 65535),
        username TEXT NOT NULL,
        group_id INTEGER REFERENCES server_groups(id) ON DELETE SET NULL,
        credential_ref TEXT,
        host_key_fingerprint TEXT,
        monitor_enabled INTEGER NOT NULL DEFAULT 1 CHECK(monitor_enabled IN (0,1)),
        created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
        updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
        UNIQUE(host, port, username)
    );
    CREATE TABLE IF NOT EXISTS server_tags (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE
    );
    CREATE TABLE IF NOT EXISTS server_tag_relations (
        server_id INTEGER NOT NULL REFERENCES servers(id) ON DELETE CASCADE,
        tag_id INTEGER NOT NULL REFERENCES server_tags(id) ON DELETE CASCADE,
        PRIMARY KEY(server_id, tag_id)
    );
    CREATE TABLE IF NOT EXISTS command_templates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        command TEXT NOT NULL,
        description TEXT NOT NULL DEFAULT '',
        risk_level TEXT NOT NULL DEFAULT 'normal' CHECK(risk_level IN ('safe','normal','dangerous')),
        created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
    );
    CREATE TABLE IF NOT EXISTS command_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        server_id INTEGER REFERENCES servers(id) ON DELETE SET NULL,
        command TEXT NOT NULL,
        exit_code INTEGER,
        stdout TEXT NOT NULL DEFAULT '',
        stderr TEXT NOT NULL DEFAULT '',
        started_at TEXT NOT NULL,
        finished_at TEXT,
        confirmed INTEGER NOT NULL DEFAULT 0 CHECK(confirmed IN (0,1))
    );
    CREATE TABLE IF NOT EXISTS operation_audit (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        occurred_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
        actor TEXT NOT NULL DEFAULT 'local-user',
        action TEXT NOT NULL,
        target TEXT NOT NULL DEFAULT '',
        detail TEXT NOT NULL DEFAULT '',
        success INTEGER NOT NULL DEFAULT 1 CHECK(success IN (0,1))
    );
    CREATE TABLE IF NOT EXISTS app_settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL,
        updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
    );
    CREATE INDEX IF NOT EXISTS idx_servers_group ON servers(group_id);
    CREATE INDEX IF NOT EXISTS idx_command_history_server_time ON command_history(server_id, started_at);
    CREATE INDEX IF NOT EXISTS idx_operation_audit_time ON operation_audit(occurred_at);
    """,
}


class _ClosingConnection(sqlite3.Connection):
    """Connection context manager that also closes its handle on exit."""

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


class Database:
    """Versioned SQLite store with foreign keys and safe incremental migrations."""

    def __init__(self, path: str | Path, *, timeout: float = 10.0) -> None:
        self.path = Path(path).expanduser().resolve()
        self.timeout = timeout
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(
            self.path, timeout=self.timeout, factory=_ClosingConnection
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=10000")
        return conn

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        conn = self.connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _initialize(self) -> None:
        with self.connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)")
            row = conn.execute("SELECT version FROM schema_version LIMIT 1").fetchone()
            current = int(row[0]) if row else 0
            if current > SCHEMA_VERSION:
                raise RuntimeError(
                    f"Database schema {current} is newer than supported {SCHEMA_VERSION}"
                )
            for version in range(current + 1, SCHEMA_VERSION + 1):
                script = _MIGRATIONS.get(version)
                if script is None:
                    raise RuntimeError(f"Missing database migration {version}")
                conn.executescript("BEGIN IMMEDIATE;\n" + script)
                conn.execute("DELETE FROM schema_version")
                conn.execute("INSERT INTO schema_version(version) VALUES (?)", (version,))
                conn.commit()

    @property
    def schema_version(self) -> int:
        with self.connect() as conn:
            row = conn.execute("SELECT version FROM schema_version LIMIT 1").fetchone()
            return int(row[0]) if row else 0

    def integrity_check(self) -> str:
        with self.connect() as conn:
            return str(conn.execute("PRAGMA integrity_check").fetchone()[0])
