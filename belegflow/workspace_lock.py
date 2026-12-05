"""Exclusive interprocess workspace locking."""

import os
from contextlib import contextmanager
from pathlib import Path


class WorkspaceBusyError(RuntimeError):
    """The workspace is currently locked."""


@contextmanager
def workspace_lock(database_path: Path):
    """Hold an exclusive lock for the workspace."""

    database_path = Path(database_path).resolve()
    database_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    lock_path = database_path.with_suffix(
        database_path.suffix + ".lock"
    )

    with lock_path.open("a+b") as handle:
        handle.seek(0)

        if os.name == "nt":
            import msvcrt

            try:
                msvcrt.locking(
                    handle.fileno(),
                    msvcrt.LK_NBLCK,
                    1,
                )
            except OSError as exc:
                raise WorkspaceBusyError(
                    "Workspace unavailable or already locked."
                ) from exc

            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(
                    handle.fileno(),
                    msvcrt.LK_UNLCK,
                    1,
                )

        elif os.name == "posix":
            import fcntl

            try:
                fcntl.flock(
                    handle.fileno(),
                    fcntl.LOCK_EX | fcntl.LOCK_NB,
                )
            except OSError as exc:
                raise WorkspaceBusyError(
                    "Workspace unavailable or already locked."
                ) from exc

            try:
                yield
            finally:
                fcntl.flock(
                    handle.fileno(),
                    fcntl.LOCK_UN,
                )

        else:
            raise RuntimeError(
                "Unsupported operating system."
            )
