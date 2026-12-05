"""Verified offline database recovery."""

import json
import os
import shutil
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from .password_manager import (
    checksum,
    verify_database,
    flush_file,
)

from .workspace_lock import workspace_lock


def reject_sidecars(path: Path) -> None:
    for suffix in ("-wal", "-shm", "-journal"):
        if Path(str(path) + suffix).exists():
            raise RuntimeError(
                "Database sidecars detected."
            )


def copy_verified(
    source: Path,
    destination: Path,
    expected_hash: str,
) -> None:
    if source.is_symlink() or not source.is_file():
        raise RuntimeError("Invalid source file.")

    with source.open("rb") as reader:
        with destination.open("xb") as writer:
            shutil.copyfileobj(reader, writer)

            writer.flush()
            os.fsync(writer.fileno())

    if checksum(destination) != expected_hash:
        raise RuntimeError("Copy checksum mismatch.")


def create_backup(
    database: Path,
    destination: Path,
    password: str,
) -> Path:
    database = Path(database).absolute()
    destination = Path(destination).absolute()

    with workspace_lock(database):
        verify_database(database, password)

        source_hash = checksum(database)

        stamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S_%f"
        )

        folder = destination / (
            f"BelegFlow_Backup_{stamp}"
        )

        folder.mkdir(
            parents=True,
            exist_ok=False,
        )

        try:
            target = folder / "belegflow.db"

            copy_verified(
                database,
                target,
                source_hash,
            )

            verify_database(target, password)

            if checksum(database) != source_hash:
                raise RuntimeError(
                    "Source database changed."
                )

            manifest = {
                "format": "belegflow_backup_v1",
                "filename": "belegflow.db",
                "sha256": source_hash,
                "size": target.stat().st_size,
                "created_at": datetime.now().isoformat(),
            }

            (folder / "manifest.json").write_text(
                json.dumps(manifest, indent=2),
                encoding="utf-8",
            )

        except BaseException:
            shutil.rmtree(folder)
            raise

        return folder


def inspect_backup(folder: Path) -> tuple[Path, str]:
    folder = Path(folder)

    manifest_path = folder / "manifest.json"
    database = folder / "belegflow.db"

    if (
        manifest_path.is_symlink()
        or not manifest_path.is_file()
        or manifest_path.stat().st_size > 65536
    ):
        raise RuntimeError("Invalid backup manifest.")

    manifest = json.loads(
        manifest_path.read_text(encoding="utf-8")
    )

    if manifest.get("format") != "belegflow_backup_v1":
        raise RuntimeError("Unsupported backup format.")

    if manifest.get("filename") != "belegflow.db":
        raise RuntimeError("Invalid backup filename.")

    if database.is_symlink() or not database.is_file():
        raise RuntimeError("Backup database missing.")

    if database.stat().st_size != manifest.get("size"):
        raise RuntimeError("Backup size mismatch.")

    expected_hash = manifest.get("sha256")

    if checksum(database) != expected_hash:
        raise RuntimeError("Backup checksum mismatch.")

    reject_sidecars(database)

    return database, expected_hash


def restore_backup(
    database: Path,
    folder: Path,
    backup_password: str,
    *,
    confirmed: bool = False,
) -> Path | None:
    if confirmed is not True:
        raise ValueError("Explicit confirmation required.")

    database = Path(database).absolute()

    with workspace_lock(database):
        reject_sidecars(database)

        source, expected_hash = inspect_backup(folder)

        if source.resolve() == database.resolve():
            raise RuntimeError(
                "Backup and destination are identical."
            )

        if database.is_symlink():
            raise RuntimeError(
                "Invalid destination database."
            )

        archive = None

        with TemporaryDirectory(
            prefix="belegflow_recovery_",
            dir=database.parent,
        ) as directory:
            candidate = Path(directory) / "candidate.db"

            copy_verified(
                source,
                candidate,
                expected_hash,
            )

            verify_database(
                candidate,
                backup_password,
            )

            if checksum(candidate) != expected_hash:
                raise RuntimeError(
                    "Candidate checksum changed."
                )

            original_hash = None

            if database.exists():
                if not database.is_file():
                    raise RuntimeError(
                        "Invalid recovery destination."
                    )

                original_hash = checksum(database)

                archive_dir = (
                    database.parent / "recovery_archives"
                )

                archive_dir.mkdir(
                    parents=True,
                    exist_ok=True,
                )

                stamp = datetime.now().strftime(
                    "%Y%m%d_%H%M%S_%f"
                )

                archive = archive_dir / (
                    f"before_restore_{stamp}.db"
                )

                copy_verified(
                    database,
                    archive,
                    original_hash,
                )

            reject_sidecars(database)
            reject_sidecars(candidate)

            if original_hash is not None:
                if checksum(database) != original_hash:
                    raise RuntimeError(
                        "Original database changed."
                    )
            elif database.exists():
                raise RuntimeError(
                    "Unexpected destination database."
                )

            flush_file(candidate)

            os.replace(candidate, database)

        return archive
