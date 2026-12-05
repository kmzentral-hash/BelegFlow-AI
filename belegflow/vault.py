import hashlib
import uuid
from pathlib import Path

from .database import connection

MAX_FILE_SIZE = 25 * 1024 * 1024

ALLOWED_EXTENSIONS = {
    ".pdf",
    ".jpg",
    ".jpeg",
    ".png",
    ".tiff",
    ".tif",
    ".webp",
    ".docx",
    ".xlsx",
    ".odt",
    ".ods",
    ".csv",
    ".txt",
    ".xml",
}


def import_document(db_path, password, source):
    source = Path(source)

    if source.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise ValueError("Unsupported file extension")

    if not source.is_file():
        raise FileNotFoundError("Source file unavailable")

    with source.open("rb") as stream:
        data = stream.read(MAX_FILE_SIZE + 1)

    if not data or len(data) > MAX_FILE_SIZE:
        raise ValueError("Invalid document size")

    digest = hashlib.sha256(data).hexdigest()

    with connection(db_path, password) as con:
        con.execute("BEGIN IMMEDIATE")

        existing = con.execute(
            "SELECT id FROM documents WHERE sha256 = ?",
            (digest,),
        ).fetchone()

        if existing:
            return {"id": existing[0], "duplicate": True}

        document_id = str(uuid.uuid4())

        con.execute(
            """
            INSERT INTO documents
                (id, filename, sha256, size_bytes, content)
            VALUES (?, ?, ?, ?, ?)
            """,
            (document_id, source.name, digest, len(data), data),
        )

        con.execute(
            "INSERT INTO audit_log (action, document_id) VALUES (?, ?)",
            ("IMPORT", document_id),
        )

    return {"id": document_id, "duplicate": False}


def list_documents(db_path, password):
    with connection(db_path, password) as con:
        rows = con.execute(
            """
            SELECT id, filename, sha256, size_bytes, created_at
            FROM documents
            ORDER BY created_at DESC, id
            """
        ).fetchall()

    keys = ("id", "filename", "sha256", "size_bytes", "created_at")
    return [dict(zip(keys, row, strict=True)) for row in rows]


def read_document(db_path, password, document_id):
    with connection(db_path, password) as con:
        row = con.execute(
            "SELECT content, sha256 FROM documents WHERE id = ?",
            (document_id,),
        ).fetchone()

        if row is None:
            raise KeyError("Document not found")

        data, digest = row

        if hashlib.sha256(data).hexdigest() != digest:
            raise RuntimeError("Document integrity check failed")

        con.execute(
            "INSERT INTO audit_log (action, document_id) VALUES (?, ?)",
            ("READ", document_id),
        )

    return data
