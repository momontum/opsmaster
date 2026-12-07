"""Consistent SQLite backup and restore helpers."""
from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


def backup_database(source: str | Path, destination: str | Path) -> Path:
    """Create a transactionally consistent SQLite backup and verify it."""
    src = Path(source).expanduser().resolve()
    dst = Path(destination).expanduser().resolve()
    if not src.is_file():
        raise FileNotFoundError(src)
    if src == dst:
        raise ValueError("Backup destination must differ from source")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        raise FileExistsError(dst)
    try:
        with closing(sqlite3.connect(src)) as source_conn, closing(
            sqlite3.connect(dst)
        ) as target_conn:
            with source_conn, target_conn:
                source_conn.backup(target_conn)
                result = target_conn.execute("PRAGMA integrity_check").fetchone()[0]
                if result != "ok":
                    raise RuntimeError(f"Backup integrity check failed: {result}")
    except Exception:
        dst.unlink(missing_ok=True)
        raise
    return dst


def restore_database(backup: str | Path, destination: str | Path) -> Path:
    """Restore from a verified backup without overwriting an existing database."""
    src = Path(backup).expanduser().resolve()
    dst = Path(destination).expanduser().resolve()
    if not src.is_file():
        raise FileNotFoundError(src)
    if src == dst:
        raise ValueError("Restore source and destination must differ")
    if dst.exists():
        raise FileExistsError(dst)
    with closing(sqlite3.connect(src)) as source_conn:
        with source_conn:
            check = source_conn.execute("PRAGMA integrity_check").fetchone()[0]
            if check != "ok":
                raise RuntimeError(f"Backup is not valid: {check}")
            dst.parent.mkdir(parents=True, exist_ok=True)
            try:
                with closing(sqlite3.connect(dst)) as target_conn:
                    with target_conn:
                        source_conn.backup(target_conn)
                        restored = target_conn.execute(
                            "PRAGMA integrity_check"
                        ).fetchone()[0]
                        if restored != "ok":
                            raise RuntimeError(
                                f"Restored database is not valid: {restored}"
                            )
            except Exception:
                dst.unlink(missing_ok=True)
                raise
    return dst


def timestamped_backup_path(folder: str | Path, stem: str = "opsmaster") -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return Path(folder) / f"{stem}_{stamp}.sqlite3"
