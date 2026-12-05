"""Offline SQLCipher password rotation."""

import hashlib
import os
import shutil
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from .database import connection
from .workspace_lock import workspace_lock


def validate_password(password: str) -> None:
    if (
        not isinstance(password, str)
        or not 12 <= len(password) <= 256
        or not password.strip()
        or "\x00" in password
    ):
        raise ValueError("Invalid password.")


def checksum(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(
            handle, "sha256"
        ).hexdigest()


def ensure_standalone(path: Path) -> None:
    if not path.is_file() or path.is_symlink():
        raise RuntimeError("Database unavailable.")

    for suffix in ("-wal", "-shm", "-journal"):
        if Path(str(path) + suffix).exists():
            raise RuntimeError(
                "Database sidecar detected."
            )

    with path.open("rb") as handle:
        if handle.read(16) == b"SQLite format 3\x00":
            raise RuntimeError(
                "Unencrypted database rejected."
            )


def verify_database(
    path: Path,
    password: str,
) -> None:
    ensure_standalone(path)

    with connection(path, password) as con:
        hmac_status = con.execute(
            "PRAGMA cipher_use_hmac"
        ).fetchone()

        if (
            hmac_status is None
            or len(hmac_status) != 1
            or str(hmac_status[0]).strip().lower()
            not in {"1", "on"}
        ):
            raise RuntimeError(
                "HMAC unavailable or disabled."
            )

        errors = con.execute(
            "PRAGMA cipher_integrity_check"
        ).fetchall()

        if errors:
            raise RuntimeError(
                "Cipher integrity verification failed."
            )

        result = con.execute(
            "PRAGMA integrity_check"
        ).fetchall()

        if result != [("ok",)]:
            raise RuntimeError(
                "Database integrity verification failed."
            )

        tables = {
            row[0]
            for row in con.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type = 'table'"
            )
        }

        if not {"documents", "audit_log"} <= tables:
            raise RuntimeError(
                "Invalid BelegFlow database."
            )


def flush_file(path: Path) -> None:
    with path.open("r+b") as handle:
        os.fsync(handle.fileno())


def rotate_password(
    database_path: Path,
    old_password: str,
    new_password: str,
    confirmation: str,
) -> Path:
    validate_password(old_password)
    validate_password(new_password)

    if new_password != confirmation:
        raise ValueError("Password confirmation mismatch.")

    if new_password == old_password:
        raise ValueError("Choose a different password.")

    database_path = Path(database_path).absolute()

    with workspace_lock(database_path):
        verify_database(
            database_path,
            old_password,
        )

        original_hash = checksum(database_path)

        archive = database_path.parent / "password_archives"

        archive.mkdir(
            parents=True,
            exist_ok=True,
        )

        stamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S_%f"
        )

        backup = archive / (
            f"belegflow_before_rekey_{stamp}.db"
        )

        with backup.open("xb") as destination:
            with database_path.open("rb") as source:
                shutil.copyfileobj(source, destination)

            destination.flush()
            os.fsync(destination.fileno())

        if checksum(backup) != original_hash:
            raise RuntimeError("Backup checksum mismatch.")

        verify_database(backup, old_password)

        with TemporaryDirectory(
            prefix="belegflow_rekey_",
            dir=database_path.parent,
        ) as directory:
            candidate = Path(directory) / "candidate.db"

            shutil.copyfile(backup, candidate)

            with connection(
                candidate,
                old_password,
            ) as con:
                if con.execute(
                    "PRAGMA journal_mode = DELETE"
                ).fetchone() != ("delete",):
                    raise RuntimeError(
                        "Unsupported journal mode."
                    )

                escaped = new_password.replace(
                    "'", "''"
                )

                con.execute(
                    f"PRAGMA rekey = '{escaped}'"
                )

            verify_database(
                candidate,
                new_password,
            )

            try:
                with connection(
                    candidate,
                    old_password,
                ):
                    pass
            except Exception:
                pass
            else:
                raise RuntimeError(
                    "Old password remains valid."
                )

            ensure_standalone(candidate)
            ensure_standalone(database_path)

            flush_file(candidate)

            if checksum(database_path) != original_hash:
                raise RuntimeError(
                    "Original database changed."
                )

            os.replace(candidate, database_path)

        return backup
