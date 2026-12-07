from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from opsmaster_core.backup import backup_database, restore_database
from opsmaster_core.database import Database


class DatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db_path = self.root / "data" / "opsmaster.sqlite3"
        self.db = Database(self.db_path)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_initial_schema_and_foreign_keys(self) -> None:
        self.assertEqual(self.db.schema_version, 1)
        with self.db.connect() as conn:
            tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertTrue({"servers", "server_groups", "server_tags", "command_history", "operation_audit"}.issubset(tables))
            self.assertEqual(conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)

    def test_transaction_rolls_back(self) -> None:
        with self.assertRaises(RuntimeError):
            with self.db.transaction() as conn:
                conn.execute("INSERT INTO server_groups(name) VALUES ('temporary')")
                raise RuntimeError("force rollback")
        with self.db.connect() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM server_groups").fetchone()[0], 0)

    def test_server_unique_constraint_and_valid_port(self) -> None:
        with self.db.connect() as conn:
            conn.execute("INSERT INTO servers(name,host,port,username) VALUES ('a','10.0.0.1',22,'ops')")
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("INSERT INTO servers(name,host,port,username) VALUES ('b','10.0.0.1',22,'ops')")
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("INSERT INTO servers(name,host,port,username) VALUES ('c','10.0.0.2',70000,'ops')")

    def test_backup_and_restore(self) -> None:
        with self.db.connect() as conn:
            conn.execute("INSERT INTO server_groups(name) VALUES ('production')")
        backup = backup_database(self.db_path, self.root / "backup.sqlite3")
        restored = restore_database(backup, self.root / "restored.sqlite3")
        copy = Database(restored)
        with copy.connect() as conn:
            self.assertEqual(conn.execute("SELECT name FROM server_groups").fetchone()[0], "production")
        self.assertEqual(copy.integrity_check(), "ok")

    def test_backup_does_not_overwrite(self) -> None:
        destination = self.root / "existing.sqlite3"
        destination.write_text("keep", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            backup_database(self.db_path, destination)
        self.assertEqual(destination.read_text(encoding="utf-8"), "keep")


if __name__ == "__main__":
    unittest.main()
