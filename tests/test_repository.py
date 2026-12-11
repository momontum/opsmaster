from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from opsmaster_core.database import Database
from opsmaster_core.repository import ServerRepository


class ServerRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.temp.name) / "opsmaster.sqlite3")
        self.repo = ServerRepository(self.db)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_group_and_server_crud(self) -> None:
        group_id = self.repo.create_group(" Production ", description="核心业务")
        server_id = self.repo.add_server(
            name=" app-01 ", host="10.0.0.10", username="ops",
            group_id=group_id, port="2222", credential_ref="opsmaster:test",
        )
        server = self.repo.get_server(server_id)
        self.assertEqual(server["name"], "app-01")
        self.assertEqual(server["port"], 2222)
        self.assertEqual(server["credential_ref"], "opsmaster:test")
        self.assertEqual(len(self.repo.list_servers(group_id=group_id)), 1)

        self.repo.update_server(server_id, name="app-primary", monitor_enabled=False)
        updated = self.repo.get_server(server_id)
        self.assertEqual(updated["name"], "app-primary")
        self.assertEqual(updated["monitor_enabled"], 0)
        self.assertEqual(self.repo.list_servers(monitor_enabled=True), [])

        self.repo.delete_server(server_id)
        self.assertIsNone(self.repo.get_server(server_id))

    def test_tags_are_deduplicated_and_replaceable(self) -> None:
        server_id = self.repo.add_server(name="db-01", host="10.0.0.11", username="dbadmin")
        self.repo.set_tags(server_id, ["database", " production ", "database", ""])
        self.assertEqual(self.repo.get_tags(server_id), ["database", "production"])
        self.repo.set_tags(server_id, ["staging"])
        self.assertEqual(self.repo.get_tags(server_id), ["staging"])

    def test_invalid_input_and_unknown_fields_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.repo.add_server(name="bad", host="10.0.0.12", username="ops", port=70000)
        with self.assertRaises(ValueError):
            self.repo.add_server(name="bad", host="10.0.0.12", username="ops", password="secret")
        with self.assertRaises(ValueError):
            self.repo.add_server(name=" ", host="10.0.0.12", username="ops")
        with self.assertRaises(ValueError):
            self.repo.create_group(" ")

    def test_monitor_enabled_normalizes_string_booleans(self) -> None:
        server_id = self.repo.add_server(
            name="monitored", host="10.0.0.15", username="ops",
            monitor_enabled="false",
        )
        self.assertEqual(self.repo.get_server(server_id)["monitor_enabled"], 0)

        self.repo.update_server(server_id, monitor_enabled="YES")
        self.assertEqual(self.repo.get_server(server_id)["monitor_enabled"], 1)

        self.repo.update_server(server_id, monitor_enabled="0")
        self.assertEqual(self.repo.get_server(server_id)["monitor_enabled"], 0)

    def test_monitor_enabled_rejects_ambiguous_values(self) -> None:
        with self.assertRaises(ValueError):
            self.repo.add_server(
                name="invalid-monitor", host="10.0.0.16", username="ops",
                monitor_enabled="sometimes",
            )

    def test_duplicate_server_and_missing_group_are_database_errors(self) -> None:
        self.repo.add_server(name="one", host="10.0.0.13", username="ops")
        with self.assertRaises(sqlite3.IntegrityError):
            self.repo.add_server(name="two", host="10.0.0.13", username="ops")
        with self.assertRaises(sqlite3.IntegrityError):
            self.repo.add_server(
                name="orphan", host="10.0.0.14", username="ops", group_id=99999
            )


    def test_search_servers_matches_name_host_and_username(self) -> None:
        prod = self.repo.create_group("production")
        self.repo.add_server(name="api-prod", host="10.20.0.1", username="deploy",
                             group_id=prod, monitor_enabled=True)
        self.repo.add_server(name="db-stage", host="10.20.0.2", username="database",
                             monitor_enabled=False)
        self.assertEqual([x["name"] for x in self.repo.search_servers("API")], ["api-prod"])
        self.assertEqual([x["name"] for x in self.repo.search_servers("10.20")],
                         ["api-prod", "db-stage"])
        self.assertEqual([x["name"] for x in self.repo.search_servers("database")],
                         ["db-stage"])
        self.assertEqual([x["name"] for x in self.repo.search_servers(
            "10.20", group_id=prod, monitor_enabled=True)], ["api-prod"])

    def test_search_servers_escapes_like_wildcards(self) -> None:
        self.repo.add_server(name="node_1", host="10.0.0.21", username="ops")
        self.repo.add_server(name="nodeX1", host="10.0.0.22", username="ops")
        self.repo.add_server(name="node%2", host="10.0.0.23", username="ops")
        self.repo.add_server(name="node!3", host="10.0.0.24", username="ops")
        self.assertEqual([x["name"] for x in self.repo.search_servers("_")], ["node_1"])
        self.assertEqual([x["name"] for x in self.repo.search_servers("%")], ["node%2"])
        self.assertEqual([x["name"] for x in self.repo.search_servers("!")], ["node!3"])

    def test_missing_records_raise_key_error_for_mutations(self) -> None:
        with self.assertRaises(KeyError):
            self.repo.update_server(999, name="missing")
        with self.assertRaises(KeyError):
            self.repo.delete_server(999)
        with self.assertRaises(KeyError):
            self.repo.set_tags(999, ["test"])


if __name__ == "__main__":
    unittest.main()
