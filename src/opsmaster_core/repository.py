"""Repository operations for OpsMaster server inventory.

The repository is deliberately UI- and SSH-independent. Secrets are represented
only by credential_ref values managed by the operating system credential store.
"""
from __future__ import annotations

import sqlite3
from typing import Any, Iterable

from .database import Database


_SERVER_FIELDS = {
    "name", "host", "port", "username", "group_id", "credential_ref",
    "host_key_fingerprint", "monitor_enabled",
}


class ServerRepository:
    """Validated CRUD operations over the versioned local inventory database."""

    def __init__(self, database: Database) -> None:
        self.database = database

    @staticmethod
    def _as_bool(value: Any, *, field: str) -> int:
        """Normalize common boolean representations without Python truthiness traps."""
        if isinstance(value, bool):
            return int(value)
        if isinstance(value, int) and value in (0, 1):
            return value
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"1", "true", "yes", "on"}:
                return 1
            if normalized in {"0", "false", "no", "off"}:
                return 0
        raise ValueError(f"{field} must be a boolean value")

    @staticmethod
    def _server_values(values: dict[str, Any], *, partial: bool = False) -> dict[str, Any]:
        unknown = set(values) - _SERVER_FIELDS
        if unknown:
            raise ValueError(f"Unsupported server fields: {', '.join(sorted(unknown))}")
        data = dict(values)
        if not partial:
            for field in ("name", "host", "username"):
                if not str(data.get(field, "")).strip():
                    raise ValueError(f"{field} must not be empty")
            data.setdefault("port", 22)
            data.setdefault("monitor_enabled", 1)
        for field in ("name", "host", "username"):
            if field in data:
                data[field] = str(data[field]).strip()
                if not data[field]:
                    raise ValueError(f"{field} must not be empty")
        if "port" in data:
            try:
                data["port"] = int(data["port"])
            except (TypeError, ValueError) as exc:
                raise ValueError("port must be an integer") from exc
            if not 1 <= data["port"] <= 65535:
                raise ValueError("port must be between 1 and 65535")
        if "monitor_enabled" in data:
            data["monitor_enabled"] = ServerRepository._as_bool(
                data["monitor_enabled"], field="monitor_enabled"
            )
        if "group_id" in data and data["group_id"] is not None:
            data["group_id"] = int(data["group_id"])
        return data

    def create_group(self, name: str, *, parent_id: int | None = None,
                     description: str = "") -> int:
        name = name.strip()
        if not name:
            raise ValueError("Group name must not be empty")
        with self.database.transaction() as conn:
            cursor = conn.execute(
                "INSERT INTO server_groups(name,parent_id,description) VALUES (?,?,?)",
                (name, parent_id, description.strip()),
            )
            return int(cursor.lastrowid)

    def list_groups(self) -> list[dict[str, Any]]:
        with self.database.connect() as conn:
            rows = conn.execute(
                "SELECT id,name,parent_id,description,created_at "
                "FROM server_groups ORDER BY name COLLATE NOCASE"
            ).fetchall()
            return [dict(row) for row in rows]

    def add_server(self, **values: Any) -> int:
        data = self._server_values(values)
        columns = list(data)
        placeholders = ",".join("?" for _ in columns)
        sql = f"INSERT INTO servers ({','.join(columns)}) VALUES ({placeholders})"
        with self.database.transaction() as conn:
            cursor = conn.execute(sql, [data[key] for key in columns])
            return int(cursor.lastrowid)

    def get_server(self, server_id: int) -> dict[str, Any] | None:
        with self.database.connect() as conn:
            row = conn.execute(
                "SELECT id,name,host,port,username,group_id,credential_ref,"
                "host_key_fingerprint,monitor_enabled,created_at,updated_at "
                "FROM servers WHERE id=?",
                (int(server_id),),
            ).fetchone()
            return dict(row) if row else None

    def list_servers(self, *, group_id: int | None = None,
                     monitor_enabled: bool | None = None) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if group_id is not None:
            clauses.append("group_id=?")
            params.append(int(group_id))
        if monitor_enabled is not None:
            clauses.append("monitor_enabled=?")
            params.append(int(monitor_enabled))
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with self.database.connect() as conn:
            rows = conn.execute(
                "SELECT id,name,host,port,username,group_id,credential_ref,"
                "host_key_fingerprint,monitor_enabled,created_at,updated_at "
                f"FROM servers{where} ORDER BY name COLLATE NOCASE,id",
                params,
            ).fetchall()
            return [dict(row) for row in rows]

    def search_servers(self, query: str, *, group_id: int | None = None,
                       monitor_enabled: bool | None = None) -> list[dict[str, Any]]:
        """Search server name, host, or username; filters compose with the query."""
        query = str(query).strip()
        clauses: list[str] = []
        params: list[Any] = []
        if query:
            # Use a single-character SQL escape marker. Backslash is not an
            # escape character in SQLite string literals, so ESCAPE '\\'
            # accidentally supplies two characters and raises OperationalError.
            escaped = query.replace("!", "!!").replace("%", "!%").replace("_", "!_")
            pattern = f"%{escaped}%"
            clauses.append("(name LIKE ? ESCAPE '!' COLLATE NOCASE "
                           "OR host LIKE ? ESCAPE '!' COLLATE NOCASE "
                           "OR username LIKE ? ESCAPE '!' COLLATE NOCASE)")
            params.extend([pattern, pattern, pattern])
        if group_id is not None:
            clauses.append("group_id=?")
            params.append(int(group_id))
        if monitor_enabled is not None:
            clauses.append("monitor_enabled=?")
            params.append(int(monitor_enabled))
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with self.database.connect() as conn:
            rows = conn.execute(
                "SELECT id,name,host,port,username,group_id,credential_ref,"
                "host_key_fingerprint,monitor_enabled,created_at,updated_at "
                f"FROM servers{where} ORDER BY name COLLATE NOCASE,id",
                params,
            ).fetchall()
            return [dict(row) for row in rows]

    def update_server(self, server_id: int, **changes: Any) -> None:
        if not changes:
            return
        data = self._server_values(changes, partial=True)
        assignments = ",".join(f"{key}=?" for key in data)
        values = list(data.values()) + [int(server_id)]
        with self.database.transaction() as conn:
            cursor = conn.execute(
                f"UPDATE servers SET {assignments}, "
                "updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=?",
                values,
            )
            if cursor.rowcount != 1:
                raise KeyError(f"Server {server_id} does not exist")

    def delete_server(self, server_id: int) -> None:
        with self.database.transaction() as conn:
            cursor = conn.execute("DELETE FROM servers WHERE id=?", (int(server_id),))
            if cursor.rowcount != 1:
                raise KeyError(f"Server {server_id} does not exist")

    def set_tags(self, server_id: int, tags: Iterable[str]) -> None:
        normalized = sorted({str(tag).strip() for tag in tags if str(tag).strip()})
        with self.database.transaction() as conn:
            exists = conn.execute("SELECT 1 FROM servers WHERE id=?", (int(server_id),)).fetchone()
            if not exists:
                raise KeyError(f"Server {server_id} does not exist")
            for tag in normalized:
                conn.execute("INSERT OR IGNORE INTO server_tags(name) VALUES (?)", (tag,))
            conn.execute("DELETE FROM server_tag_relations WHERE server_id=?", (int(server_id),))
            if normalized:
                placeholders = ",".join("?" for _ in normalized)
                tag_rows = conn.execute(
                    f"SELECT id FROM server_tags WHERE name IN ({placeholders})",
                    normalized,
                ).fetchall()
                conn.executemany(
                    "INSERT INTO server_tag_relations(server_id,tag_id) VALUES (?,?)",
                    [(int(server_id), int(row[0])) for row in tag_rows],
                )

    def get_tags(self, server_id: int) -> list[str]:
        with self.database.connect() as conn:
            rows = conn.execute(
                "SELECT t.name FROM server_tags t "
                "JOIN server_tag_relations r ON r.tag_id=t.id "
                "WHERE r.server_id=? ORDER BY t.name COLLATE NOCASE",
                (int(server_id),),
            ).fetchall()
            return [str(row[0]) for row in rows]
