import csv
import hashlib
import json
import re
import uuid
from pathlib import Path

from .accounting import initialize_accounting, load_entry
from .database import connection
from .finance_ledger import from_cents, validate_date

SCHEMA = """
CREATE TABLE IF NOT EXISTS posting_preparations (
    id TEXT PRIMARY KEY,
    entry_id TEXT NOT NULL,
    assignment_version INTEGER NOT NULL,
    counter_account TEXT NOT NULL,
    debit_credit TEXT NOT NULL
        CHECK(debit_credit IN ('S', 'H')),
    tax_key TEXT NOT NULL,
    posting_text TEXT NOT NULL,
    review_note TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(entry_id, assignment_version)
        REFERENCES accounting_assignments(entry_id, version)
);

CREATE INDEX IF NOT EXISTS idx_posting_entry
ON posting_preparations(entry_id);
"""


HEADERS = [
    "Betrag_Brutto",
    "Soll_Haben",
    "Waehrung",
    "Konto",
    "Gegenkonto",
    "Steuerschluessel",
    "Buchungsdatum",
    "Belegdatum",
    "Rechnungsnummer",
    "Buchungstext",
    "Kontenrahmen",
    "Wirtschaftsjahr",
    "Dokument_ID",
    "Eintrag_ID",
    "Kontierungsversion",
]


def initialize_postings(db_path, password):
    initialize_accounting(db_path, password)

    with connection(db_path, password) as con:
        con.executescript(SCHEMA)


def latest_assignment(con, entry_id):
    row = con.execute(
        """
        SELECT version, framework,
               fiscal_year, account_number
        FROM accounting_assignments
        WHERE entry_id = ?
        ORDER BY version DESC
        LIMIT 1
        """,
        (entry_id,),
    ).fetchone()

    if row is None:
        raise ValueError("Approved assignment required")

    return row


def validate_posting_input(
    counter_account,
    debit_credit,
    tax_key,
    posting_text,
    review_note,
    confirmed,
):
    if confirmed is not True:
        raise ValueError("Explicit confirmation required")

    if not isinstance(counter_account, str):
        raise ValueError("Invalid counter account")

    if not re.fullmatch(r"[0-9]{4,8}", counter_account):
        raise ValueError("Invalid counter account")

    if debit_credit not in {"S", "H"}:
        raise ValueError("Invalid debit/credit marker")

    if not isinstance(tax_key, str):
        raise ValueError("Invalid tax key")

    if not re.fullmatch(r"[0-9]{0,4}", tax_key):
        raise ValueError("Invalid tax key format")

    if not isinstance(posting_text, str):
        raise ValueError("Invalid posting text")

    if not posting_text.strip() or len(posting_text) > 60:
        raise ValueError("Invalid posting text length")

    if any(ord(char) < 32 for char in posting_text):
        raise ValueError("Invalid posting text characters")

    if not review_note.strip() or len(review_note) > 2000:
        raise ValueError("Review note required")


def prepare_posting(
    db_path,
    password,
    entry_id,
    counter_account,
    debit_credit,
    tax_key,
    posting_text,
    review_note,
    confirmed=False,
):
    validate_posting_input(
        counter_account,
        debit_credit,
        tax_key,
        posting_text,
        review_note,
        confirmed,
    )

    initialize_postings(db_path, password)

    preparation_id = str(uuid.uuid4())

    with connection(db_path, password) as con:
        con.execute("BEGIN IMMEDIATE")

        entry = load_entry(con, entry_id)

        version, framework, year, account = latest_assignment(con, entry_id)

        if counter_account == account:
            raise ValueError("Identical account and counter account")

        exists = con.execute(
            """
            SELECT account_number
            FROM accounting_accounts
            WHERE framework = ?
              AND fiscal_year = ?
              AND account_number = ?
            """,
            (framework, year, counter_account),
        ).fetchone()

        if exists is None:
            raise ValueError("Counter account not registered")

        con.execute(
            """
            INSERT INTO posting_preparations (
                id, entry_id, assignment_version,
                counter_account, debit_credit,
                tax_key, posting_text, review_note
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                preparation_id,
                entry_id,
                version,
                counter_account,
                debit_credit,
                tax_key,
                posting_text.strip(),
                review_note.strip(),
            ),
        )

        con.execute(
            """
            INSERT INTO audit_log
                (action, document_id)
            VALUES ('POSTING_PREPARED', ?)
            """,
            (entry["document_id"],),
        )

    return {
        "id": preparation_id,
        "entry_id": entry_id,
        "account": account,
        "counter_account": counter_account,
        "framework": framework,
        "fiscal_year": year,
        "assignment_version": version,
        "prepared": True,
        "posted": False,
        "datev_import_verified": False,
    }


def validate_reporting_period(
    framework,
    fiscal_year,
    date_from,
    date_to,
):
    validate_date(date_from)
    validate_date(date_to)

    if framework not in {"SKR03", "SKR04"}:
        raise ValueError("Invalid framework")

    if type(fiscal_year) is not int:
        raise ValueError("Invalid fiscal year")

    if not 2000 <= fiscal_year <= 2100:
        raise ValueError("Invalid fiscal year")

    if date_from > date_to:
        raise ValueError("Invalid period")

    if int(date_from[:4]) != fiscal_year or int(date_to[:4]) != fiscal_year:
        raise ValueError("Period outside fiscal year")


def collect_preparations(
    db_path,
    password,
    framework,
    fiscal_year,
    date_from,
    date_to,
):
    validate_reporting_period(
        framework,
        fiscal_year,
        date_from,
        date_to,
    )

    initialize_postings(db_path, password)

    rows = []
    issues = []

    with connection(db_path, password) as con:
        con.execute("BEGIN")

        entries = con.execute(
            """
            SELECT e.id, e.document_id,
                   e.booking_date, e.currency,
                   e.gross_cents,
                   e.review_version,
                   r.invoice_json
            FROM finance_entries e
            JOIN invoice_reviews r
              ON r.document_id = e.document_id
              AND r.version = e.review_version
            LEFT JOIN finance_cancellations c
              ON c.entry_id = e.id
            WHERE c.entry_id IS NULL
              AND e.booking_date BETWEEN ? AND ?
            ORDER BY e.booking_date, e.id
            LIMIT 10001
            """,
            (date_from, date_to),
        ).fetchall()

        if len(entries) > 10000:
            raise ValueError("Too many finance entries")

        for entry in entries:
            entry_id = entry[0]

            try:
                load_entry(con, entry_id)

                version, selected_framework, year, account = latest_assignment(
                    con, entry_id
                )

                if selected_framework != framework or year != fiscal_year:
                    raise ValueError("Accounting framework mismatch")

                preparation = con.execute(
                    """
                    SELECT counter_account,
                           debit_credit, tax_key,
                           posting_text
                    FROM posting_preparations
                    WHERE entry_id = ?
                      AND assignment_version = ?
                    ORDER BY rowid DESC
                    LIMIT 1
                    """,
                    (entry_id, version),
                ).fetchone()

                if preparation is None:
                    raise ValueError("Posting preparation missing")

                invoice = json.loads(entry[6])

                invoice_date = validate_date(invoice["invoice_date"])

                invoice_number = invoice.get("invoice_number")

                if not isinstance(invoice_number, str) or not invoice_number.strip():
                    raise ValueError("Invoice number missing")

                if entry[3] != "EUR" or entry[4] <= 0:
                    raise ValueError("Unsupported amount or currency")

                rows.append(
                    [
                        from_cents(entry[4]),
                        preparation[1],
                        entry[3],
                        account,
                        preparation[0],
                        preparation[2],
                        entry[2],
                        invoice_date,
                        invoice_number,
                        preparation[3],
                        framework,
                        fiscal_year,
                        entry[1],
                        entry_id,
                        version,
                    ]
                )

            except (ValueError, KeyError) as exc:
                issues.append(
                    {
                        "entry_id": entry_id,
                        "reason": str(exc),
                    }
                )

    return {
        "headers": HEADERS,
        "rows": rows,
        "issues": issues,
        "ready_for_manual_review": (bool(rows) and not issues),
        "datev_import_verified": False,
        "posted": False,
    }


def protect_csv_cell(value):
    if isinstance(value, str) and (
        value.lstrip().startswith(("=", "+", "-", "@"))
        or value.startswith(("\t", "\r", "\n"))
    ):
        return "'" + value

    return value


def export_preparations(
    db_path,
    password,
    framework,
    fiscal_year,
    date_from,
    date_to,
    output_directory,
    confirmed=False,
):
    if confirmed is not True:
        raise ValueError("Explicit export confirmation required")

    result = collect_preparations(
        db_path,
        password,
        framework,
        fiscal_year,
        date_from,
        date_to,
    )

    if not result["ready_for_manual_review"]:
        raise ValueError("Unresolved posting issues")

    directory = Path(output_directory).resolve()

    if not directory.is_dir():
        raise ValueError("Invalid output directory")

    name = (
        f"BelegFlow_Buchungsvorbereitung_"
        f"{framework}_{fiscal_year}_"
        f"{uuid.uuid4().hex[:12]}.csv"
    )

    target = directory / name
    created = False

    try:
        with target.open(
            "x",
            encoding="utf-8-sig",
            newline="",
        ) as handle:
            created = True

            writer = csv.writer(
                handle,
                delimiter=";",
                quoting=csv.QUOTE_ALL,
            )

            writer.writerow(result["headers"])

            for row in result["rows"]:
                writer.writerow([protect_csv_cell(value) for value in row])

        digest = hashlib.sha256(target.read_bytes()).hexdigest()

    except Exception:
        if created:
            target.unlink(missing_ok=True)
        raise

    return {
        "path": str(target),
        "rows": len(result["rows"]),
        "sha256": digest,
        "format": "belegflow_preparation_csv_v1",
        "encrypted": False,
        "datev_import_verified": False,
        "posted": False,
        "manual_review_required": True,
    }
