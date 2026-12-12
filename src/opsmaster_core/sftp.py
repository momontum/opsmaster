"""UI-independent helpers for SFTP operations.

The UI/worker layer can pass SFTPProgressReporter as Paramiko's callback
argument and marshal emitted progress values onto the Qt main thread.
"""
from __future__ import annotations

import posixpath
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True, slots=True)
class SFTPProgress:
    """Snapshot of one SFTP transfer callback."""

    transferred: int
    total: int | None
    percent: float | None
    complete: bool


class SFTPProgressReporter:
    """Adapt Paramiko's (transferred, total) callback to typed snapshots.

    Total may be zero for an empty file or unavailable in some adapters.
    Percentage is capped at 100 so an oversized final callback cannot produce
    an invalid progress-bar value.
    """

    def __init__(self, callback: Callable[[SFTPProgress], None]) -> None:
        if not callable(callback):
            raise TypeError("callback must be callable")
        self._callback = callback

    def __call__(self, transferred: int, total: int | None) -> None:
        if isinstance(transferred, bool) or not isinstance(transferred, int):
            raise TypeError("transferred must be an integer")
        if transferred < 0:
            raise ValueError("transferred must not be negative")
        if total is not None:
            if isinstance(total, bool) or not isinstance(total, int):
                raise TypeError("total must be an integer or None")
            if total < 0:
                raise ValueError("total must not be negative")

        if total is None:
            percent = None
            complete = False
        elif total == 0:
            percent = 100.0
            complete = True
        else:
            percent = min(100.0, transferred * 100.0 / total)
            complete = transferred >= total

        self._callback(SFTPProgress(
            transferred=transferred,
            total=total,
            percent=percent,
            complete=complete,
        ))


def remote_path_join(base: str, *parts: str) -> str:
    """Join remote paths with POSIX rules, independent of the local OS."""
    if not isinstance(base, str) or not base:
        raise ValueError("base must be a non-empty remote path")
    if any(not isinstance(part, str) for part in parts):
        raise TypeError("remote path parts must be strings")
    return posixpath.normpath(posixpath.join(base, *parts))


def sftp_put_with_progress(sftp, local_path: str, remote_path: str,
                           callback: Callable[[SFTPProgress], None]):
    """Upload a file and normalize Paramiko transfer callbacks."""
    return sftp.put(local_path, remote_path,
                    callback=SFTPProgressReporter(callback))


def sftp_get_with_progress(sftp, remote_path: str, local_path: str,
                           callback: Callable[[SFTPProgress], None]):
    """Download a file and normalize Paramiko transfer callbacks."""
    return sftp.get(remote_path, local_path,
                    callback=SFTPProgressReporter(callback))
