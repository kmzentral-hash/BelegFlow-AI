from contextlib import contextmanager
from pathlib import Path

from sqlcipher3 import dbapi2 as sqlite  # type: ignore[import-untyped]

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    sha256 TEXT NOT NULL UNIQUE,
    size_bytes INTEGER NOT NULL,
    content BLOB NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    action TEXT NOT NULL,
    document_id TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(document_id) REFERENCES documents(id)
);
"""


@contextmanager
def connection(path: Path, password: str):
    if not password or len(password) < 12:
        raise ValueError("Password must contain at least 12 characters")

    if "\x00" in password:
        raise ValueError("Invalid password")

    con = sqlite.connect(str(path), timeout=10)

    try:
        escaped = password.replace("'", "''")
        con.execute(f"PRAGMA key = '{escaped}'")

        if not con.execute("PRAGMA cipher_version").fetchone():
            raise RuntimeError("SQLCipher unavailable")

        con.execute("SELECT count(*) FROM sqlite_master")
        con.execute("PRAGMA foreign_keys = ON")
        con.execute("PRAGMA temp_store = MEMORY")
        con.execute("PRAGMA secure_delete = ON")

        yield con
        con.commit()

    except Exception:
        con.rollback()
        raise

    finally:
        con.close()


def initialize(path: Path, password: str):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with connection(path, password) as con:
        con.executescript(SCHEMA)
