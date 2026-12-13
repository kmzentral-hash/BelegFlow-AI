import hashlib
import json
import uuid
from datetime import date
from urllib.parse import urlparse

from .database import connection
from .knowledge import split_text
from .ollama_client import EMBED_MODEL, embed, similarity

ALLOWED_DOMAINS = {
    "gesetze-im-internet.de",
    "www.gesetze-im-internet.de",
    "bundesfinanzministerium.de",
    "www.bundesfinanzministerium.de",
    "elster.de",
    "www.elster.de",
    "datev.de",
    "www.datev.de",
    "developer.datev.de",
}


SCHEMA = """
CREATE TABLE IF NOT EXISTS tax_sources (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    source_url TEXT NOT NULL,
    category TEXT NOT NULL,
    reference_date TEXT NOT NULL,
    rights_note TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    content TEXT NOT NULL,
    reviewed INTEGER NOT NULL DEFAULT 0,
    imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(source_url, content_hash, reference_date)
);

CREATE TABLE IF NOT EXISTS tax_chunks (
    source_id TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    vector_json TEXT NOT NULL,
    model TEXT NOT NULL,
    PRIMARY KEY(source_id, chunk_index),
    FOREIGN KEY(source_id)
        REFERENCES tax_sources(id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_tax_sources_url
ON tax_sources(source_url);
"""


def initialize_tax_knowledge(db_path, password):
    with connection(db_path, password) as con:
        con.executescript(SCHEMA)


def validate_source_url(url):
    parsed = urlparse(url)

    if (
        parsed.scheme != "https"
        or parsed.hostname not in ALLOWED_DOMAINS
        or parsed.username
        or parsed.password
        or parsed.port not in (None, 443)
    ):
        raise ValueError("Source URL not allowed")

    return url


MAX_SOURCES = 40
MAX_SOURCE_CHARS = 6000
SOURCE_FIELDS = (
    "id", "title", "source_url", "category", "reference_date", "rights_note",
    "content_hash", "reviewed",
)
SOURCE_COLUMNS = ", ".join(SOURCE_FIELDS)


def as_source(row, fields=SOURCE_FIELDS):
    source = dict(zip(fields, row, strict=True))
    source["reviewed"] = bool(source["reviewed"])
    return source


def list_sources(db_path, password):
    initialize_tax_knowledge(db_path, password)

    with connection(db_path, password) as con:
        rows = con.execute(
            f"SELECT {SOURCE_COLUMNS} FROM tax_sources "  # constant columns
            "ORDER BY imported_at DESC, id LIMIT ?",
            (MAX_SOURCES,),
        ).fetchall()

    return [as_source(row) for row in rows]


def get_source(db_path, password, source_id):
    initialize_tax_knowledge(db_path, password)

    with connection(db_path, password) as con:
        row = con.execute(
            f"SELECT {SOURCE_COLUMNS}, content FROM tax_sources WHERE id = ?",
            (source_id,),
        ).fetchone()

    if row is None:
        raise KeyError("Source not found")

    return as_source(row, (*SOURCE_FIELDS, "content"))


def import_knowledge(
    db_path, password, title, source_url, category, reference_date, content, rights_note,
):
    source_url = validate_source_url(source_url.strip())
    parsed_date = date.fromisoformat(reference_date)
    if parsed_date.isoformat() != reference_date or parsed_date > date.today():
        raise ValueError("Invalid reference date")

    title, category, content, rights_note = (
        title.strip(), category.strip(), content.strip(), rights_note.strip()
    )
    if not title or len(title) > 250 or not category or len(category) > 100:
        raise ValueError("Invalid source metadata")
    if not rights_note or len(rights_note) > 1000:
        raise ValueError("Usage rights must be documented")
    if not content or len(content) > MAX_SOURCE_CHARS:
        raise ValueError("Invalid source content")

    initialize_tax_knowledge(db_path, password)
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()

    with connection(db_path, password) as con:
        con.execute("BEGIN IMMEDIATE")
        existing = con.execute(
            "SELECT id, reviewed FROM tax_sources "
            "WHERE source_url = ? AND content_hash = ? AND reference_date = ?",
            (source_url, digest, reference_date),
        ).fetchone()
        if existing:
            return {"id": existing[0], "duplicate": True, "reviewed": bool(existing[1])}

        if con.execute("SELECT COUNT(*) FROM tax_sources").fetchone()[0] >= MAX_SOURCES:
            raise ValueError("Source limit reached")

        source_id = str(uuid.uuid4())
        con.execute(
            "INSERT INTO tax_sources (id, title, source_url, category, reference_date, "
            "rights_note, content_hash, content, reviewed) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)",
            (source_id, title, source_url, category, reference_date, rights_note, digest, content),
        )

    return {"id": source_id, "duplicate": False, "reviewed": False}


def review_source(db_path, password, source_id, expected_hash):
    current = get_source(db_path, password, source_id)
    if current["content_hash"] != expected_hash:
        raise ValueError("Source content has changed")
    if current["reviewed"]:
        return {"id": source_id, "reviewed": True, "already_reviewed": True}

    # Store only locally; index only explicitly reviewed source excerpts.
    chunks = split_text(current["content"])
    vectors = [embed(chunk) for chunk in chunks]
    rows = [
        (source_id, index, chunk, json.dumps(vector, allow_nan=False), EMBED_MODEL)
        for index, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True))
    ]

    with connection(db_path, password) as con:
        con.execute("BEGIN IMMEDIATE")
        result = con.execute(
            "UPDATE tax_sources SET reviewed = 1 "
            "WHERE id = ? AND content_hash = ? AND reviewed = 0",
            (source_id, expected_hash),
        )
        if result.rowcount != 1:
            raise ValueError("Source review conflict")

        con.execute("DELETE FROM tax_chunks WHERE source_id = ?", (source_id,))
        con.executemany(
            "INSERT INTO tax_chunks (source_id, chunk_index, content, vector_json, model) "
            "VALUES (?, ?, ?, ?, ?)",
            rows,
        )

    return {"id": source_id, "reviewed": True, "already_reviewed": False}


def search_knowledge(db_path, password, question, limit=5):
    if not question.strip() or len(question) > 600:
        raise ValueError("Invalid search query")

    if not 1 <= limit <= 20:
        raise ValueError("Invalid result limit")

    initialize_tax_knowledge(db_path, password)

    with connection(db_path, password) as con:
        rows = con.execute(
            """
            SELECT s.id, s.title, s.source_url,
                   s.category, s.reference_date,
                   s.rights_note, c.content,
                   c.vector_json
            FROM tax_chunks c
            JOIN tax_sources s ON s.id = c.source_id
            WHERE c.model = ?
              AND s.reviewed = 1
            """,
            (EMBED_MODEL,),
        ).fetchall()

    if not rows:
        return []

    query_vector = embed(question, query=True)
    results = []

    for row in rows:
        vector = json.loads(row[7])

        if len(vector) != len(query_vector):
            continue

        results.append(
            {
                "source_id": row[0],
                "title": row[1],
                "url": row[2],
                "category": row[3],
                "reference_date": row[4],
                "rights_note": row[5],
                "excerpt": row[6],
                "score": similarity(query_vector, vector),
                "current_validity_verified": False,
            }
        )

    results.sort(
        key=lambda item: item["score"],
        reverse=True,
    )

    return results[:limit]
