from __future__ import annotations

import unittest

from opsmaster_core.sftp import (SFTPProgress, SFTPProgressReporter, remote_path_join,\n                                 sftp_get_with_progress, sftp_put_with_progress)


class SFTPProgressReporterTests(unittest.TestCase):
    def test_reports_percentage_and_completion(self) -> None:
        updates: list[SFTPProgress] = []
        reporter = SFTPProgressReporter(updates.append)

        reporter(25, 100)
        reporter(100, 100)

        self.assertEqual(updates, [
            SFTPProgress(25, 100, 25.0, False),
            SFTPProgress(100, 100, 100.0, True),
        ])

    def test_caps_percentage_when_callback_exceeds_total(self) -> None:
        updates: list[SFTPProgress] = []
        SFTPProgressReporter(updates.append)(120, 100)
        self.assertEqual(updates[0].percent, 100.0)
        self.assertTrue(updates[0].complete)

    def test_handles_unknown_and_empty_transfer_sizes(self) -> None:
        updates: list[SFTPProgress] = []
        reporter = SFTPProgressReporter(updates.append)
        reporter(12, None)
        reporter(0, 0)

        self.assertIsNone(updates[0].percent)
        self.assertFalse(updates[0].complete)
        self.assertEqual(updates[1].percent, 100.0)
        self.assertTrue(updates[1].complete)

    def test_rejects_invalid_callback_values(self) -> None:
        reporter = SFTPProgressReporter(lambda _: None)
        for transferred, total in [(-1, 10), (1, -1), (True, 10), (1, True)]:
            with self.subTest(transferred=transferred, total=total):
                with self.assertRaises((TypeError, ValueError)):
                    reporter(transferred, total)

    def test_requires_callable_callback(self) -> None:
        with self.assertRaises(TypeError):
            SFTPProgressReporter(None)  # type: ignore[arg-type]


class SFTPTransferTests(unittest.TestCase):
    def test_upload_forwards_and_normalizes_paramiko_progress(self) -> None:
        class FakeSFTP:
            def put(self, local_path, remote_path, callback):
                self.paths = (local_path, remote_path)
                callback(25, 100)
                callback(100, 100)
                return "uploaded"

        sftp = FakeSFTP()
        updates: list[SFTPProgress] = []
        result = sftp_put_with_progress(sftp, "local.bin", "/remote.bin", updates.append)

        self.assertEqual(result, "uploaded")
        self.assertEqual(sftp.paths, ("local.bin", "/remote.bin"))
        self.assertEqual(updates, [
            SFTPProgress(25, 100, 25.0, False),
            SFTPProgress(100, 100, 100.0, True),
        ])

    def test_download_forwards_and_normalizes_paramiko_progress(self) -> None:
        class FakeSFTP:
            def get(self, remote_path, local_path, callback):
                self.paths = (remote_path, local_path)
                callback(3, 8)
                callback(8, 8)
                return "downloaded"

        sftp = FakeSFTP()
        updates: list[SFTPProgress] = []
        result = sftp_get_with_progress(sftp, "/remote.bin", "local.bin", updates.append)

        self.assertEqual(result, "downloaded")
        self.assertEqual(sftp.paths, ("/remote.bin", "local.bin"))
        self.assertEqual(updates, [
            SFTPProgress(3, 8, 37.5, False),
            SFTPProgress(8, 8, 100.0, True),
        ])


class RemotePathTests(unittest.TestCase):
    def test_joins_remote_paths_using_posix_separators(self) -> None:
        self.assertEqual(remote_path_join("/var/log", "nginx", "access.log"),
                         "/var/log/nginx/access.log")

    def test_normalizes_parent_segments_and_root(self) -> None:
        self.assertEqual(remote_path_join("/var/log/nginx", "..", "syslog"),
                         "/var/log/syslog")
        self.assertEqual(remote_path_join("/", "tmp", "file.txt"), "/tmp/file.txt")

    def test_rejects_invalid_base_and_parts(self) -> None:
        with self.assertRaises(ValueError):
            remote_path_join("", "file")
        with self.assertRaises(TypeError):
            remote_path_join("/tmp", None)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
