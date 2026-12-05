import hashlib
import json
import math

from .database import connection
from .document_parser import extract_text
from .invoice_analysis import analyze_document
from .ollama_client import EMBED_MODEL, embed, similarity

SCHEMA = """
CREATE TABLE IF NOT EXISTS document_knowledge (
    document_id TEXT PRIMARY KEY,
    extracted_text TEXT NOT NULL,
    invoice_json TEXT NOT NULL,
    validation_json TEXT NOT NULL,
    analysis_model TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(document_id) REFERENCES documents(id)
);

CREATE TABLE IF NOT EXISTS document_embeddings (
    document_id TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    chunk_text TEXT NOT NULL,
    vector_json TEXT NOT NULL,
    model TEXT NOT NULL,
    PRIMARY KEY(document_id, chunk_index),
    FOREIGN KEY(document_id)
        REFERENCES document_knowledge(document_id)
);

CREATE TABLE IF NOT EXISTS processing_status (
    document_id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    error_code TEXT,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(document_id) REFERENCES documents(id)
);
"""


def initialize_knowledge(db_path, password):
    with connection(db_path, password) as con:
        con.executescript(SCHEMA)


def split_text(text, size=600, overlap=80):
    if not 0 <= overlap < size <= 1000:
        raise ValueError("Invalid chunk configuration")

    chunks = []
    position = 0

    while position < len(text):
        end = min(position + size, len(text))
        chunk = text[position:end].strip()

        if chunk:
            chunks.append(chunk)

        if end == len(text):
            break

        position = end - overlap

    if len(chunks) > 200:
        raise ValueError("Document exceeds indexing limit")

    return chunks


def process_document(db_path, password, document_id):
    initialize_knowledge(db_path, password)

    with connection(db_path, password) as con:
        row = con.execute(
            """
            SELECT filename, content, sha256
            FROM documents WHERE id = ?
            """,
            (document_id,),
        ).fetchone()

        if row is None:
            raise KeyError("Document not found")

        filename, data, digest = row

        if hashlib.sha256(data).hexdigest() != digest:
            raise RuntimeError("Document integrity failure")

        con.execute(
            """
            INSERT INTO processing_status
                (document_id, status)
            VALUES (?, 'processing')
            ON CONFLICT(document_id) DO UPDATE SET
                status = 'processing',
                error_code = NULL,
                updated_at = CURRENT_TIMESTAMP
            """,
            (document_id,),
        )

    try:
        text = extract_text(filename, data)
        analysis = analyze_document(text)
        chunks = split_text(text)

        vectors = []

        for chunk in chunks:
            vector = embed(chunk)
            vectors.append(vector)

        with connection(db_path, password) as con:
            con.execute("BEGIN IMMEDIATE")

            con.execute(
                """
                INSERT INTO document_knowledge (
                    document_id, extracted_text,
                    invoice_json, validation_json,
                    analysis_model
                )
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(document_id) DO UPDATE SET
                    extracted_text = excluded.extracted_text,
                    invoice_json = excluded.invoice_json,
                    validation_json = excluded.validation_json,
                    analysis_model = excluded.analysis_model,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    document_id,
                    text,
                    json.dumps(analysis["invoice"], ensure_ascii=False),
                    json.dumps(analysis["validation"], ensure_ascii=False),
                    analysis["model"],
                ),
            )

            con.execute(
                """
                DELETE FROM document_embeddings
                WHERE document_id = ?
                """,
                (document_id,),
            )

            con.executemany(
                """
                INSERT INTO document_embeddings (
                    document_id, chunk_index,
                    chunk_text, vector_json, model
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (
                        document_id,
                        index,
                        chunk,
                        json.dumps(vector, allow_nan=False),
                        EMBED_MODEL,
                    )
                    for index, (chunk, vector) in enumerate(
                        zip(chunks, vectors, strict=True)
                    )
                ],
            )

            con.execute(
                """
                UPDATE processing_status
                SET status = 'review_required',
                    error_code = NULL,
                    updated_at = CURRENT_TIMESTAMP
                WHERE document_id = ?
                """,
                (document_id,),
            )

            con.execute(
                """
                INSERT INTO audit_log
                    (action, document_id)
                VALUES ('ANALYZE', ?)
                """,
                (document_id,),
            )

        return {
            "document_id": document_id,
            "status": "review_required",
            "chunks": len(chunks),
            "analysis": analysis,
        }

    except Exception as exc:
        with connection(db_path, password) as con:
            con.execute(
                """
                UPDATE processing_status
                SET status = 'failed',
                    error_code = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE document_id = ?
                """,
                (type(exc).__name__, document_id),
            )

        raise


def get_knowledge(db_path, password, document_id):
    with connection(db_path, password) as con:
        row = con.execute(
            """
            SELECT k.extracted_text, k.invoice_json,
                   k.validation_json, k.analysis_model
            FROM document_knowledge k
            JOIN processing_status p
                ON p.document_id = k.document_id
            WHERE k.document_id = ?
              AND p.status = 'review_required'
            """,
            (document_id,),
        ).fetchone()

    if row is None:
        raise KeyError("Document analysis unavailable")

    return {
        "document_id": document_id,
        "text": row[0],
        "invoice": json.loads(row[1]),
        "validation": json.loads(row[2]),
        "model": row[3],
    }


def semantic_search(db_path, password, query, limit=5):
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Empty search query")

    if len(query) > 600:
        raise ValueError("Search query too long")

    if not 1 <= limit <= 20:
        raise ValueError("Invalid search limit")

    query_vector = embed(query, query=True)

    results = []

    with connection(db_path, password) as con:
        rows = con.execute(
            """
            SELECT e.document_id, d.filename,
                   e.chunk_index, e.chunk_text,
                   e.vector_json
            FROM document_embeddings e
            JOIN documents d ON d.id = e.document_id
            JOIN processing_status p
                ON p.document_id = e.document_id
            WHERE e.model = ?
              AND p.status = 'review_required'
            """,
            (EMBED_MODEL,),
        )

        for document_id, filename, index, text, raw in rows:
            vector = json.loads(raw)

            if len(vector) != len(query_vector):
                continue

            if not all(
                isinstance(x, (int, float)) and math.isfinite(x) for x in vector
            ):
                continue

            score = similarity(query_vector, vector)

            results.append(
                {
                    "document_id": document_id,
                    "filename": filename,
                    "chunk_index": index,
                    "excerpt": text,
                    "score": score,
                    "review_required": True,
                }
            )

    results.sort(
        key=lambda item: item["score"],
        reverse=True,
    )

    return results[:limit]
