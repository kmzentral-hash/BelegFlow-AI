import json
import re
import uuid
from collections import defaultdict
from datetime import date
from decimal import Decimal

from .database import connection
from .invoice_review import initialize_reviews

SCHEMA = """
CREATE TABLE IF NOT EXISTS finance_entries (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    review_version INTEGER NOT NULL,
    direction TEXT NOT NULL
        CHECK(direction IN ('income', 'expense')),
    booking_date TEXT NOT NULL,
    currency TEXT NOT NULL,
    net_cents INTEGER NOT NULL,
    tax_cents INTEGER NOT NULL,
    gross_cents INTEGER NOT NULL,
    category TEXT NOT NULL,
    note TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(document_id, review_version)
        REFERENCES invoice_reviews(document_id, version)
);

CREATE TABLE IF NOT EXISTS finance_cancellations (
    entry_id TEXT PRIMARY KEY,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(entry_id) REFERENCES finance_entries(id)
);

CREATE TABLE IF NOT EXISTS finance_payments (
    id TEXT PRIMARY KEY,
    entry_id TEXT NOT NULL,
    payment_date TEXT NOT NULL,
    amount_cents INTEGER NOT NULL
        CHECK(amount_cents > 0),
    reference TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(entry_id, reference),
    FOREIGN KEY(entry_id) REFERENCES finance_entries(id)
);

CREATE INDEX IF NOT EXISTS idx_finance_documents
ON finance_entries(document_id);

CREATE INDEX IF NOT EXISTS idx_finance_payments_entry
ON finance_payments(entry_id);
"""


def initialize_ledger(db_path, password):
    initialize_reviews(db_path, password)

    with connection(db_path, password) as con:
        con.executescript(SCHEMA)


def to_cents(value):
    if not isinstance(value, str):
        raise ValueError("Amount must be a decimal string")

    if not re.fullmatch(r"\d{1,12}\.\d{2}", value):
        raise ValueError("Invalid monetary amount")

    amount = Decimal(value)

    return int(amount * 100)


def from_cents(value):
    return format(
        Decimal(value) / Decimal(100),
        ".2f",
    )


def validate_date(value):
    if not isinstance(value, str):
        raise ValueError("Invalid date")

    parsed = date.fromisoformat(value)

    if parsed.isoformat() != value:
        raise ValueError("Date must use ISO format")

    return value


def create_entry(
    db_path,
    password,
    document_id,
    direction,
    booking_date,
    category="Sonstiges",
    note="",
    confirmed=False,
):
    if confirmed is not True:
        raise ValueError("Explicit confirmation required")

    if direction not in {"income", "expense"}:
        raise ValueError("Invalid finance direction")

    validate_date(booking_date)

    if not category.strip() or len(category) > 120:
        raise ValueError("Invalid category")

    if len(note) > 2000:
        raise ValueError("Note too long")

    initialize_ledger(db_path, password)

    entry_id = str(uuid.uuid4())

    with connection(db_path, password) as con:
        con.execute("BEGIN IMMEDIATE")

        existing = con.execute(
            """
            SELECT e.id FROM finance_entries e
            LEFT JOIN finance_cancellations c
                ON c.entry_id = e.id
            WHERE e.document_id = ?
              AND c.entry_id IS NULL
            """,
            (document_id,),
        ).fetchone()

        if existing:
            raise ValueError("Document already registered")

        row = con.execute(
            """
            SELECT r.version, r.invoice_json
            FROM invoice_reviews r
            JOIN invoice_review_state s
                ON s.document_id = r.document_id
                AND s.version = r.version
            WHERE r.document_id = ?
              AND s.status = 'approved'
            """,
            (document_id,),
        ).fetchone()

        if row is None:
            raise ValueError("Approved invoice required")

        version, raw = row
        invoice = json.loads(raw)

        if invoice.get("currency") != "EUR":
            raise ValueError("Only EUR currently supported")

        net = to_cents(invoice["net_amount"])
        tax = to_cents(invoice["tax_amount"])
        gross = to_cents(invoice["gross_amount"])

        if net + tax != gross or gross <= 0:
            raise ValueError("Invalid invoice totals")

        con.execute(
            """
            INSERT INTO finance_entries (
                id, document_id, review_version,
                direction, booking_date, currency,
                net_cents, tax_cents, gross_cents,
                category, note
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                entry_id,
                document_id,
                version,
                direction,
                booking_date,
                "EUR",
                net,
                tax,
                gross,
                category.strip(),
                note.strip(),
            ),
        )

        con.execute(
            """
            INSERT INTO audit_log
                (action, document_id)
            VALUES ('FINANCE_ENTRY_CREATED', ?)
            """,
            (document_id,),
        )

    return get_entry(db_path, password, entry_id)


def get_entry(db_path, password, entry_id):
    initialize_ledger(db_path, password)

    with connection(db_path, password) as con:
        row = con.execute(
            """
            SELECT e.id, e.document_id, e.review_version,
                   e.direction, e.booking_date, e.currency,
                   e.net_cents, e.tax_cents, e.gross_cents,
                   e.category, e.note,
                   c.entry_id IS NOT NULL,
                   COALESCE((
                       SELECT SUM(p.amount_cents)
                       FROM finance_payments p
                       WHERE p.entry_id = e.id
                   ), 0),
                   s.status, s.version
            FROM finance_entries e
            LEFT JOIN finance_cancellations c
                ON c.entry_id = e.id
            LEFT JOIN invoice_review_state s
                ON s.document_id = e.document_id
            WHERE e.id = ?
            """,
            (entry_id,),
        ).fetchone()

    if row is None:
        raise KeyError("Finance entry not found")

    paid = row[12]
    gross = row[8]

    review_current = row[13] == "approved" and row[14] == row[2]

    if row[11]:
        status = "cancelled"
    elif paid == 0:
        status = "open"
    elif paid < gross:
        status = "partially_paid"
    else:
        status = "paid"

    return {
        "id": row[0],
        "document_id": row[1],
        "review_version": row[2],
        "direction": row[3],
        "booking_date": row[4],
        "currency": row[5],
        "net_amount": from_cents(row[6]),
        "tax_amount": from_cents(row[7]),
        "gross_amount": from_cents(gross),
        "category": row[9],
        "note": row[10],
        "status": status,
        "paid_amount": from_cents(paid),
        "open_amount": from_cents(gross - paid),
        "review_current": review_current,
    }


def record_payment(
    db_path,
    password,
    entry_id,
    amount,
    payment_date,
    reference,
    confirmed=False,
):
    if confirmed is not True:
        raise ValueError("Explicit confirmation required")

    cents = to_cents(amount)

    if cents <= 0:
        raise ValueError("Payment must be positive")

    validate_date(payment_date)

    if payment_date > date.today().isoformat():
        raise ValueError("Future payment date")

    if not isinstance(reference, str) or not reference.strip() or len(reference) > 200:
        raise ValueError("Payment reference required")

    reference = reference.strip()

    initialize_ledger(db_path, password)

    with connection(db_path, password) as con:
        con.execute("BEGIN IMMEDIATE")

        row = con.execute(
            """
            SELECT e.document_id, e.gross_cents,
                   e.review_version,
                   c.entry_id,
                   s.status, s.version
            FROM finance_entries e
            LEFT JOIN finance_cancellations c
                ON c.entry_id = e.id
            LEFT JOIN invoice_review_state s
                ON s.document_id = e.document_id
            WHERE e.id = ?
            """,
            (entry_id,),
        ).fetchone()

        if row is None:
            raise KeyError("Finance entry not found")

        if row[3] is not None:
            raise ValueError("Entry cancelled")

        if row[4] != "approved" or row[5] != row[2]:
            raise ValueError("Invoice review outdated")

        duplicate = con.execute(
            """
            SELECT id FROM finance_payments
            WHERE entry_id = ? AND reference = ?
            """,
            (entry_id, reference),
        ).fetchone()

        if duplicate:
            raise ValueError("Duplicate payment reference")

        paid = con.execute(
            """
            SELECT COALESCE(SUM(amount_cents), 0)
            FROM finance_payments WHERE entry_id = ?
            """,
            (entry_id,),
        ).fetchone()[0]

        if paid + cents > row[1]:
            raise ValueError("Payment exceeds open amount")

        con.execute(
            """
            INSERT INTO finance_payments (
                id, entry_id, payment_date,
                amount_cents, reference
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                entry_id,
                payment_date,
                cents,
                reference,
            ),
        )

        con.execute(
            """
            INSERT INTO audit_log
                (action, document_id)
            VALUES ('PAYMENT_RECORDED', ?)
            """,
            (row[0],),
        )

    return get_entry(db_path, password, entry_id)


def cancel_entry(
    db_path,
    password,
    entry_id,
    reason,
    confirmed=False,
):
    if confirmed is not True:
        raise ValueError("Explicit confirmation required")

    if not isinstance(reason, str) or not reason.strip() or len(reason) > 2000:
        raise ValueError("Cancellation reason required")

    initialize_ledger(db_path, password)

    with connection(db_path, password) as con:
        con.execute("BEGIN IMMEDIATE")

        row = con.execute(
            """
            SELECT document_id FROM finance_entries
            WHERE id = ?
            """,
            (entry_id,),
        ).fetchone()

        if row is None:
            raise KeyError("Finance entry not found")

        paid = con.execute(
            """
            SELECT COUNT(*) FROM finance_payments
            WHERE entry_id = ?
            """,
            (entry_id,),
        ).fetchone()[0]

        if paid:
            raise ValueError("Paid entries require reversal workflow")

        cancelled = con.execute(
            """
            SELECT entry_id
            FROM finance_cancellations
            WHERE entry_id = ?
            """,
            (entry_id,),
        ).fetchone()

        if cancelled:
            raise ValueError("Entry already cancelled")

        con.execute(
            """
            INSERT INTO finance_cancellations
                (entry_id, reason)
            VALUES (?, ?)
            """,
            (entry_id, reason.strip()),
        )

        con.execute(
            """
            INSERT INTO audit_log
                (action, document_id)
            VALUES ('FINANCE_ENTRY_CANCELLED', ?)
            """,
            (row[0],),
        )

    return get_entry(db_path, password, entry_id)


def list_entries(db_path, password):
    initialize_ledger(db_path, password)

    with connection(db_path, password) as con:
        ids = con.execute(
            """
            SELECT id FROM finance_entries
            ORDER BY booking_date DESC, created_at DESC, id
            """
        ).fetchall()

    return [get_entry(db_path, password, row[0]) for row in ids]


def cash_summary(
    db_path,
    password,
    date_from,
    date_to,
):
    validate_date(date_from)
    validate_date(date_to)

    if date_from > date_to:
        raise ValueError("Invalid date range")

    initialize_ledger(db_path, password)

    totals: defaultdict[str, int] = defaultdict(int)

    with connection(db_path, password) as con:
        rows = con.execute(
            """
            SELECT e.direction, p.amount_cents
            FROM finance_payments p
            JOIN finance_entries e ON e.id = p.entry_id
            LEFT JOIN finance_cancellations c
                ON c.entry_id = e.id
            WHERE p.payment_date BETWEEN ? AND ?
              AND c.entry_id IS NULL
            """,
            (date_from, date_to),
        )

        for direction, amount in rows:
            totals[direction] += amount

    return {
        "date_from": date_from,
        "date_to": date_to,
        "currency": "EUR",
        "income": from_cents(totals["income"]),
        "expenses": from_cents(totals["expense"]),
        "cash_balance": from_cents(totals["income"] - totals["expense"]),
        "basis": "manually_recorded_payments",
        "tax_return_ready": False,
    }
