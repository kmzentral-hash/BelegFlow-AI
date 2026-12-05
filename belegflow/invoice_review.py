import hashlib
import json

from .database import connection
from .invoice_analysis import InvoiceData, validate_invoice
from .knowledge import initialize_knowledge

SCHEMA = """
CREATE TABLE IF NOT EXISTS invoice_reviews (
    document_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    invoice_json TEXT NOT NULL,
    validation_json TEXT NOT NULL,
    analysis_hash TEXT NOT NULL,
    original_hash TEXT NOT NULL,
    review_note TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(document_id, version),
    FOREIGN KEY(document_id) REFERENCES documents(id)
);

CREATE TABLE IF NOT EXISTS invoice_review_state (
    document_id TEXT PRIMARY KEY,
    version INTEGER NOT NULL,
    status TEXT NOT NULL
        CHECK(status IN ('approved', 'revoked')),
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(document_id, version)
        REFERENCES invoice_reviews(document_id, version)
);
"""


def initialize_reviews(db_path, password):
    initialize_knowledge(db_path, password)

    with connection(db_path, password) as con:
        con.executescript(SCHEMA)


def approve_invoice(
    db_path,
    password,
    document_id,
    corrected_data,
    review_note,
    confirmed=False,
):
    if confirmed is not True:
        raise ValueError("Explicit confirmation required")

    if (
        not isinstance(review_note, str)
        or not review_note.strip()
        or len(review_note) > 2000
    ):
        raise ValueError("Review note required")

    if not isinstance(corrected_data, dict):
        raise ValueError("Invalid invoice data")

    initialize_reviews(db_path, password)

    with connection(db_path, password) as con:
        con.execute("BEGIN IMMEDIATE")

        row = con.execute(
            """
            SELECT k.invoice_json, d.sha256, d.content
            FROM document_knowledge k
            JOIN documents d ON d.id = k.document_id
            JOIN processing_status p
                ON p.document_id = k.document_id
            WHERE k.document_id = ?
              AND p.status = 'review_required'
            """,
            (document_id,),
        ).fetchone()

        if row is None:
            raise KeyError("Document analysis unavailable")

        raw, original_hash, original_content = row

        if hashlib.sha256(original_content).hexdigest() != original_hash:
            raise RuntimeError("Original integrity failure")

        analysis_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()

        invoice_data = json.loads(raw)
        invoice_data.update(corrected_data)

        invoice = InvoiceData.model_validate(invoice_data)

        validation = validate_invoice(invoice)

        if invoice.document_type != "invoice":
            raise ValueError("Only invoices supported")

        if validation.get("arithmetic_status") != "passed":
            raise ValueError("Arithmetic validation failed")

        if validation.get("warnings"):
            raise ValueError("Unresolved validation warnings")

        required = (
            invoice.supplier,
            invoice.invoice_number,
            invoice.invoice_date,
            invoice.currency,
            invoice.net_amount,
            invoice.tax_amount,
            invoice.gross_amount,
        )

        if any(value is None or value == "" for value in required):
            raise ValueError("Required invoice fields missing")

        version = con.execute(
            """
            SELECT COALESCE(MAX(version), 0) + 1
            FROM invoice_reviews
            WHERE document_id = ?
            """,
            (document_id,),
        ).fetchone()[0]

        validation["approved"] = True
        validation["review_required"] = False
        validation["approval_scope"] = "manual_data_review_only"

        con.execute(
            """
            INSERT INTO invoice_reviews (
                document_id, version,
                invoice_json, validation_json,
                analysis_hash, original_hash,
                review_note
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                document_id,
                version,
                invoice.model_dump_json(),
                json.dumps(validation, ensure_ascii=False),
                analysis_hash,
                original_hash,
                review_note.strip(),
            ),
        )

        con.execute(
            """
            INSERT INTO invoice_review_state (
                document_id, version, status
            )
            VALUES (?, ?, 'approved')
            ON CONFLICT(document_id) DO UPDATE SET
                version = excluded.version,
                status = 'approved',
                updated_at = CURRENT_TIMESTAMP
            """,
            (document_id, version),
        )

        con.execute(
            """
            INSERT INTO audit_log
                (action, document_id)
            VALUES ('INVOICE_APPROVED', ?)
            """,
            (document_id,),
        )

    return {
        "document_id": document_id,
        "version": version,
        "status": "approved",
        "invoice": invoice.model_dump(),
        "validation": validation,
    }


def get_review(db_path, password, document_id):
    initialize_reviews(db_path, password)

    with connection(db_path, password) as con:
        row = con.execute(
            """
            SELECT r.version,
                   r.invoice_json,
                   r.validation_json,
                   r.review_note,
                   r.created_at,
                   s.status,
                   r.original_hash,
                   r.analysis_hash
            FROM invoice_reviews r
            JOIN invoice_review_state s
                ON s.document_id = r.document_id
                AND s.version = r.version
            WHERE r.document_id = ?
            """,
            (document_id,),
        ).fetchone()

    if row is None:
        raise KeyError("No invoice review available")

    validation = json.loads(row[2])

    validation["approved"] = row[5] == "approved"
    validation["review_required"] = row[5] != "approved"

    return {
        "document_id": document_id,
        "version": row[0],
        "invoice": json.loads(row[1]),
        "validation": validation,
        "review_note": row[3],
        "created_at": row[4],
        "status": row[5],
        "original_hash": row[6],
        "analysis_hash": row[7],
    }


def review_history(db_path, password, document_id):
    initialize_reviews(db_path, password)

    with connection(db_path, password) as con:
        rows = con.execute(
            """
            SELECT version, invoice_json,
                   review_note, created_at
            FROM invoice_reviews
            WHERE document_id = ?
            ORDER BY version DESC
            """,
            (document_id,),
        ).fetchall()

    return [
        {
            "version": row[0],
            "invoice": json.loads(row[1]),
            "review_note": row[2],
            "created_at": row[3],
        }
        for row in rows
    ]


def revoke_review(db_path, password, document_id):
    initialize_reviews(db_path, password)

    with connection(db_path, password) as con:
        con.execute("BEGIN IMMEDIATE")

        result = con.execute(
            """
            UPDATE invoice_review_state
            SET status = 'revoked',
                updated_at = CURRENT_TIMESTAMP
            WHERE document_id = ?
              AND status = 'approved'
            """,
            (document_id,),
        )

        if result.rowcount != 1:
            raise KeyError("No active approval")

        con.execute(
            """
            INSERT INTO audit_log
                (action, document_id)
            VALUES ('INVOICE_REVOKED', ?)
            """,
            (document_id,),
        )

    return {
        "document_id": document_id,
        "status": "revoked",
        "approved": False,
    }
