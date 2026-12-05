import re
import unicodedata

from .database import connection
from .finance_ledger import initialize_ledger

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounting_accounts (
    framework TEXT NOT NULL
        CHECK(framework IN ('SKR03', 'SKR04')),
    fiscal_year INTEGER NOT NULL,
    account_number TEXT NOT NULL,
    account_name TEXT NOT NULL,
    direction TEXT NOT NULL
        CHECK(direction IN ('income', 'expense', 'both')),
    source_url TEXT NOT NULL,
    rights_note TEXT NOT NULL,
    PRIMARY KEY(framework, fiscal_year, account_number)
);

CREATE TABLE IF NOT EXISTS accounting_rules (
    framework TEXT NOT NULL,
    fiscal_year INTEGER NOT NULL,
    category_key TEXT NOT NULL,
    direction TEXT NOT NULL,
    account_number TEXT NOT NULL,
    confirmations INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY(
        framework, fiscal_year,
        category_key, direction, account_number
    ),
    FOREIGN KEY(framework, fiscal_year, account_number)
        REFERENCES accounting_accounts(
            framework, fiscal_year, account_number
        )
);

CREATE TABLE IF NOT EXISTS accounting_assignments (
    entry_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    framework TEXT NOT NULL,
    fiscal_year INTEGER NOT NULL,
    account_number TEXT NOT NULL,
    review_note TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(entry_id, version),
    FOREIGN KEY(entry_id)
        REFERENCES finance_entries(id),
    FOREIGN KEY(framework, fiscal_year, account_number)
        REFERENCES accounting_accounts(
            framework, fiscal_year, account_number
        )
);
"""


def initialize_accounting(db_path, password):
    initialize_ledger(db_path, password)

    with connection(db_path, password) as con:
        con.executescript(SCHEMA)


def normalize_category(value):
    if not isinstance(value, str):
        raise ValueError("Invalid category")

    result = unicodedata.normalize("NFKC", value)
    result = " ".join(result.casefold().split())

    if not result or len(result) > 250:
        raise ValueError("Invalid category")

    return result


def validate_framework(framework, fiscal_year):
    if framework not in {"SKR03", "SKR04"}:
        raise ValueError("Invalid accounting framework")

    if type(fiscal_year) is not int:
        raise ValueError("Invalid fiscal year")

    if not 2000 <= fiscal_year <= 2100:
        raise ValueError("Invalid fiscal year")


def register_account(
    db_path,
    password,
    framework,
    fiscal_year,
    account_number,
    account_name,
    direction,
    source_url,
    rights_note,
    confirmed=False,
):
    if confirmed is not True:
        raise ValueError("Explicit confirmation required")

    validate_framework(framework, fiscal_year)

    if not isinstance(account_number, str):
        raise ValueError("Account number must be text")

    if not re.fullmatch(r"[0-9]{4,8}", account_number):
        raise ValueError("Invalid account number")

    if direction not in {"income", "expense", "both"}:
        raise ValueError("Invalid account direction")

    if not account_name.strip() or len(account_name) > 250:
        raise ValueError("Invalid account name")

    if not rights_note.strip() or len(rights_note) > 2000:
        raise ValueError("Usage rights must be documented")

    if not source_url.strip() or len(source_url) > 2000:
        raise ValueError("Source required")

    initialize_accounting(db_path, password)

    with connection(db_path, password) as con:
        con.execute("BEGIN IMMEDIATE")

        existing = con.execute(
            """
            SELECT account_number
            FROM accounting_accounts
            WHERE framework = ?
              AND fiscal_year = ?
              AND account_number = ?
            """,
            (framework, fiscal_year, account_number),
        ).fetchone()

        if existing:
            raise ValueError("Account already registered")

        con.execute(
            """
            INSERT INTO accounting_accounts (
                framework, fiscal_year,
                account_number, account_name,
                direction, source_url, rights_note
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                framework,
                fiscal_year,
                account_number,
                account_name.strip(),
                direction,
                source_url.strip(),
                rights_note.strip(),
            ),
        )

    return {
        "framework": framework,
        "fiscal_year": fiscal_year,
        "account_number": account_number,
        "account_name": account_name.strip(),
        "registered": True,
    }


def load_entry(con, entry_id):
    row = con.execute(
        """
        SELECT e.document_id, e.review_version,
               e.direction, e.booking_date,
               e.category, c.entry_id,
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

    if row[5] is not None:
        raise ValueError("Finance entry cancelled")

    if row[6] != "approved" or row[7] != row[1]:
        raise ValueError("Invoice review outdated")

    return {
        "document_id": row[0],
        "review_version": row[1],
        "direction": row[2],
        "booking_date": row[3],
        "category": row[4],
    }


def suggest_accounts(
    db_path,
    password,
    entry_id,
    framework,
    fiscal_year,
):
    validate_framework(framework, fiscal_year)
    initialize_accounting(db_path, password)

    with connection(db_path, password) as con:
        entry = load_entry(con, entry_id)

        if int(entry["booking_date"][:4]) != fiscal_year:
            raise ValueError("Fiscal year mismatch")

        category = normalize_category(entry["category"])

        rows = con.execute(
            """
            SELECT a.account_number, a.account_name,
                   r.confirmations, a.source_url
            FROM accounting_rules r
            JOIN accounting_accounts a
              ON a.framework = r.framework
              AND a.fiscal_year = r.fiscal_year
              AND a.account_number = r.account_number
            WHERE r.framework = ?
              AND r.fiscal_year = ?
              AND r.category_key = ?
              AND r.direction = ?
            ORDER BY r.confirmations DESC,
                     a.account_number
            LIMIT 10
            """,
            (
                framework,
                fiscal_year,
                category,
                entry["direction"],
            ),
        ).fetchall()

    return [
        {
            "account_number": row[0],
            "account_name": row[1],
            "confirmations": row[2],
            "source_url": row[3],
            "reason": "previous_manual_assignments",
            "review_required": True,
            "approved": False,
        }
        for row in rows
    ]


def approve_assignment(
    db_path,
    password,
    entry_id,
    framework,
    fiscal_year,
    account_number,
    review_note,
    confirmed=False,
):
    if confirmed is not True:
        raise ValueError("Explicit confirmation required")

    validate_framework(framework, fiscal_year)

    if not review_note.strip() or len(review_note) > 2000:
        raise ValueError("Review note required")

    initialize_accounting(db_path, password)

    with connection(db_path, password) as con:
        con.execute("BEGIN IMMEDIATE")

        entry = load_entry(con, entry_id)

        if int(entry["booking_date"][:4]) != fiscal_year:
            raise ValueError("Fiscal year mismatch")

        account = con.execute(
            """
            SELECT account_name, direction
            FROM accounting_accounts
            WHERE framework = ?
              AND fiscal_year = ?
              AND account_number = ?
            """,
            (framework, fiscal_year, account_number),
        ).fetchone()

        if account is None:
            raise ValueError("Account not registered")

        if account[1] not in {"both", entry["direction"]}:
            raise ValueError("Account direction mismatch")

        previous = con.execute(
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

        category = normalize_category(entry["category"])

        if previous:
            if (
                previous[1] == framework
                and previous[2] == fiscal_year
                and previous[3] == account_number
            ):
                raise ValueError("Assignment unchanged")

            con.execute(
                """
                UPDATE accounting_rules
                SET confirmations = confirmations - 1
                WHERE framework = ?
                  AND fiscal_year = ?
                  AND account_number = ?
                  AND category_key = ?
                  AND direction = ?
                """,
                (
                    previous[1],
                    previous[2],
                    previous[3],
                    category,
                    entry["direction"],
                ),
            )

            con.execute(
                """
                DELETE FROM accounting_rules
                WHERE confirmations <= 0
                """
            )

        version = previous[0] + 1 if previous else 1

        con.execute(
            """
            INSERT INTO accounting_assignments (
                entry_id, version, framework,
                fiscal_year, account_number,
                review_note
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                entry_id,
                version,
                framework,
                fiscal_year,
                account_number,
                review_note.strip(),
            ),
        )

        con.execute(
            """
            INSERT INTO accounting_rules (
                framework, fiscal_year,
                category_key, direction,
                account_number, confirmations
            )
            VALUES (?, ?, ?, ?, ?, 1)
            ON CONFLICT(
                framework, fiscal_year,
                category_key, direction, account_number
            )
            DO UPDATE SET
                confirmations = confirmations + 1
            """,
            (
                framework,
                fiscal_year,
                category,
                entry["direction"],
                account_number,
            ),
        )

        con.execute(
            """
            INSERT INTO audit_log
                (action, document_id)
            VALUES ('ACCOUNTING_ASSIGNMENT', ?)
            """,
            (entry["document_id"],),
        )

    return {
        "entry_id": entry_id,
        "version": version,
        "framework": framework,
        "fiscal_year": fiscal_year,
        "account_number": account_number,
        "account_name": account[0],
        "approved": True,
        "approval_scope": "manual_account_assignment",
        "posted": False,
    }


def assignment_history(db_path, password, entry_id):
    initialize_accounting(db_path, password)

    with connection(db_path, password) as con:
        rows = con.execute(
            """
            SELECT version, framework,
                   fiscal_year, account_number,
                   review_note, created_at
            FROM accounting_assignments
            WHERE entry_id = ?
            ORDER BY version DESC
            """,
            (entry_id,),
        ).fetchall()

    keys = (
        "version",
        "framework",
        "fiscal_year",
        "account_number",
        "review_note",
        "created_at",
    )

    return [dict(zip(keys, row, strict=True)) for row in rows]
