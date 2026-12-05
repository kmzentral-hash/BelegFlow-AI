import csv
import hashlib
import io
import json
import re
import uuid
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .database import connection
from .finance_analytics import finance_analytics
from .finance_ledger import (
    from_cents,
    initialize_ledger,
    validate_date,
)

MAX_EXPORT_BYTES = 250 * 1024 * 1024
MAX_EXPORT_ROWS = 10000

ENTRY_HEADERS = [
    "Eintrag_ID",
    "Dokument_ID",
    "Belegversion",
    "Richtung",
    "Buchungsdatum",
    "Waehrung",
    "Netto",
    "Steuerbetrag",
    "Brutto",
    "Kategorie",
    "Notiz",
    "Belegpruefung_aktuell",
]

PAYMENT_HEADERS = [
    "Zahlung_ID",
    "Eintrag_ID",
    "Zahlungsdatum",
    "Betrag",
    "Referenz",
]


def safe_cell(value):
    if not isinstance(value, str):
        return value

    value = value.replace("\x00", "")

    if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(
        ("\t", "\r", "\n")
    ):
        return "'" + value

    return value


def safe_filename(value):
    name = re.sub(
        r"[^A-Za-z0-9._-]",
        "_",
        str(value),
    ).strip(" .")

    return (name or "document")[:150]


def csv_bytes(headers, rows):
    output = io.StringIO(newline="")

    writer = csv.writer(
        output,
        delimiter=";",
        quoting=csv.QUOTE_ALL,
    )

    writer.writerow(headers)

    for row in rows:
        writer.writerow([safe_cell(value) for value in row])

    return output.getvalue().encode("utf-8-sig")


def add_sheet(workbook, name, headers, rows):
    sheet = workbook.create_sheet(name)

    sheet.append(headers)
    sheet.freeze_panes = "A2"

    for cell in sheet[1]:
        cell.font = Font(
            bold=True,
            color="FFFFFF",
        )

        cell.fill = PatternFill(
            fill_type="solid",
            fgColor="202124",
        )

    for row in rows:
        sheet.append([safe_cell(value) for value in row])

    sheet.auto_filter.ref = sheet.dimensions

    for index, header in enumerate(headers, 1):
        sheet.column_dimensions[get_column_letter(index)].width = min(
            max(len(header) + 4, 18),
            42,
        )


def excel_bytes(entries, payments, analytics):
    workbook = Workbook()
    active_sheet = workbook.active

    if active_sheet is not None:
        workbook.remove(active_sheet)

    add_sheet(
        workbook,
        "Finanzregister",
        ENTRY_HEADERS,
        entries,
    )

    add_sheet(
        workbook,
        "Zahlungen",
        PAYMENT_HEADERS,
        payments,
    )

    add_sheet(
        workbook,
        "Monatsauswertung",
        [
            "Monat",
            "Einnahmen",
            "Ausgaben",
            "Zahlungssaldo",
        ],
        [
            [
                row["month"],
                row["income"],
                row["expenses"],
                row["cash_balance"],
            ]
            for row in analytics["monthly"]
        ],
    )

    add_sheet(
        workbook,
        "Qualitaetskontrolle",
        ["Eintrag_ID", "Dokument_ID", "Hinweis"],
        [
            [
                issue["entry_id"],
                issue["document_id"],
                issue["issue"],
            ]
            for issue in analytics["quality"]["issues"]
        ],
    )

    output = io.BytesIO()
    workbook.save(output)
    workbook.close()

    return output.getvalue()


def pdf_bytes(analytics):
    output = io.BytesIO()
    styles = getSampleStyleSheet()

    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        title="BelegFlow AI Finanzbericht",
        author="STUDIO M360",
    )

    flow = analytics["cash_flow"]
    outstanding = analytics["outstanding"]

    story = [
        Paragraph(
            "BELEGFLOW AI",
            styles["Title"],
        ),
        Paragraph(
            "Finanzbericht",
            styles["Heading1"],
        ),
        Paragraph(
            (analytics["date_from"] + " bis " + analytics["date_to"]),
            styles["Normal"],
        ),
        Spacer(1, 18),
    ]

    rows = [
        ["Position", "Betrag EUR"],
        ["Einnahmen", flow["income"]],
        ["Ausgaben", flow["expenses"]],
        ["Zahlungssaldo", flow["cash_balance"]],
        ["Offene Forderungen", outstanding["receivables"]],
        ["Verbindlichkeiten", outstanding["payables"]],
    ]

    table = Table(
        rows,
        colWidths=[320, 120],
    )

    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#202124")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("BACKGROUND", (0, 3), (-1, 3), colors.HexColor("#FACC15")),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("LINEBELOW", (0, 1), (-1, -1), 0.4, colors.lightgrey),
            ]
        )
    )

    story.append(table)
    story.append(Spacer(1, 18))

    story.append(
        Paragraph(
            "Monatsauswertung",
            styles["Heading2"],
        )
    )

    monthly = [["Monat", "Einnahmen", "Ausgaben", "Saldo"]]

    monthly.extend(
        [
            [
                row["month"],
                row["income"],
                row["expenses"],
                row["cash_balance"],
            ]
            for row in analytics["monthly"]
        ]
    )

    monthly_table = Table(
        monthly,
        repeatRows=1,
    )

    monthly_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#202124")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
            ]
        )
    )

    story.append(monthly_table)
    story.append(Spacer(1, 18))

    story.append(
        Paragraph(
            ("Qualitaetshinweise: " + str(analytics["quality"]["issue_count"])),
            styles["Normal"],
        )
    )

    story.append(Spacer(1, 10))

    story.append(
        Paragraph(
            "Dieser Bericht ist eine interne Finanzuebersicht. "
            "Er ist keine fertige Steuererklaerung, "
            "keine bestaetigte Umsatzsteuerzahllast "
            "und kein steuerrechtlicher Abschluss.",
            styles["Normal"],
        )
    )

    document.build(story)

    return output.getvalue()


def collect_export_data(
    db_path,
    password,
    date_from,
    date_to,
):
    entries = []
    payments = []
    originals = {}

    total_bytes = 0

    with connection(db_path, password) as con:
        con.execute("BEGIN")

        rows = con.execute(
            """
            SELECT e.id, e.document_id,
                   e.review_version, e.direction,
                   e.booking_date, e.currency,
                   e.net_cents, e.tax_cents,
                   e.gross_cents,
                   e.category, e.note,
                   s.status, s.version
            FROM finance_entries e
            LEFT JOIN finance_cancellations c
                ON c.entry_id = e.id
            LEFT JOIN invoice_review_state s
                ON s.document_id = e.document_id
            WHERE c.entry_id IS NULL
              AND (
                e.booking_date BETWEEN ? AND ?
                OR EXISTS (
                    SELECT 1 FROM finance_payments p
                    WHERE p.entry_id = e.id
                    AND p.payment_date BETWEEN ? AND ?
                )
              )
            ORDER BY e.booking_date, e.id
            LIMIT ?
            """,
            (
                date_from,
                date_to,
                date_from,
                date_to,
                MAX_EXPORT_ROWS + 1,
            ),
        ).fetchall()

        if len(rows) > MAX_EXPORT_ROWS:
            raise ValueError("Too many export entries")

        for row in rows:
            current = row[11] == "approved" and row[12] == row[2]

            entries.append(
                [
                    row[0],
                    row[1],
                    row[2],
                    row[3],
                    row[4],
                    row[5],
                    from_cents(row[6]),
                    from_cents(row[7]),
                    from_cents(row[8]),
                    row[9],
                    row[10],
                    "Ja" if current else "Nein",
                ]
            )

            if row[1] not in originals:
                original = con.execute(
                    """
                    SELECT filename, content, sha256
                    FROM documents
                    WHERE id = ?
                    """,
                    (row[1],),
                ).fetchone()

                if original is None:
                    raise RuntimeError("Original document missing")

                filename, data, digest = original

                actual = hashlib.sha256(data).hexdigest()

                if actual != digest:
                    raise RuntimeError("Original integrity failure")

                total_bytes += len(data)

                if total_bytes > MAX_EXPORT_BYTES:
                    raise ValueError("Export size limit exceeded")

                name = (
                    "Originalbelege/"
                    + safe_filename(row[1])
                    + "/"
                    + safe_filename(filename)
                )

                originals[row[1]] = {
                    "path": name,
                    "content": data,
                    "sha256": actual,
                }

        rows = con.execute(
            """
            SELECT p.id, p.entry_id,
                   p.payment_date,
                   p.amount_cents,
                   p.reference
            FROM finance_payments p
            JOIN finance_entries e
                ON e.id = p.entry_id
            LEFT JOIN finance_cancellations c
                ON c.entry_id = e.id
            WHERE c.entry_id IS NULL
              AND p.payment_date BETWEEN ? AND ?
            ORDER BY p.payment_date, p.id
            LIMIT ?
            """,
            (
                date_from,
                date_to,
                MAX_EXPORT_ROWS + 1,
            ),
        ).fetchall()

        if len(rows) > MAX_EXPORT_ROWS:
            raise ValueError("Too many export payments")

        payments = [
            [
                row[0],
                row[1],
                row[2],
                from_cents(row[3]),
                row[4],
            ]
            for row in rows
        ]

    return entries, payments, originals


def create_export(
    db_path,
    password,
    date_from,
    date_to,
    output_directory,
    confirmed=False,
):
    if confirmed is not True:
        raise ValueError("Explicit export confirmation required")

    validate_date(date_from)
    validate_date(date_to)

    if date_from > date_to:
        raise ValueError("Invalid export period")

    directory = Path(output_directory).resolve()

    if not directory.is_dir():
        raise ValueError("Export directory must exist")

    initialize_ledger(db_path, password)

    analytics = finance_analytics(
        db_path,
        password,
        date_from,
        date_to,
    )

    entries, payments, originals = collect_export_data(
        db_path,
        password,
        date_from,
        date_to,
    )

    files = {
        "Finanzregister.csv": csv_bytes(ENTRY_HEADERS, entries),
        "Zahlungen.csv": csv_bytes(PAYMENT_HEADERS, payments),
        "Finanzbericht.xlsx": excel_bytes(entries, payments, analytics),
        "Finanzbericht.pdf": pdf_bytes(analytics),
        "Finanzanalyse.json": json.dumps(
            analytics,
            ensure_ascii=False,
            indent=2,
        ).encode("utf-8"),
        "README.txt": (
            b"BELEGFLOW AI - Steuerberaterpaket\n\n"
            b"Exportdateien sind nicht verschluesselt.\n"
            b"Betragsfelder sind Dezimaltexte mit Punkt.\n"
            b"Manuelle Pruefung erforderlich.\n"
            b"Kein fertiger Steuerabschluss.\n"
            b"Kein DATEV-Buchungsstapel.\n"
            b"Keine automatische Datenuebermittlung.\n"
        ),
    }

    for original in originals.values():
        files[original["path"]] = original["content"]

    manifest = {
        "format_version": 1,
        "application": "BelegFlow AI",
        "export_id": str(uuid.uuid4()),
        "created_at": datetime.now(UTC).isoformat(),
        "date_from": date_from,
        "date_to": date_to,
        "entries": len(entries),
        "payments": len(payments),
        "original_documents": len(originals),
        "quality_issues": analytics["quality"]["issue_count"],
        "encrypted": False,
        "tax_return_ready": False,
        "files": [
            {
                "path": name,
                "size": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
            for name, data in sorted(files.items())
        ],
    }

    files["manifest.json"] = json.dumps(
        manifest,
        ensure_ascii=False,
        indent=2,
    ).encode("utf-8")

    if sum(len(data) for data in files.values()) > MAX_EXPORT_BYTES:
        raise ValueError("Export size limit exceeded")

    filename = f"BelegFlow_{date_from}_{date_to}_{uuid.uuid4().hex[:12]}.zip"

    target = directory / filename

    created = False

    try:
        with target.open("xb") as handle:
            created = True

            with zipfile.ZipFile(
                handle,
                mode="w",
                compression=zipfile.ZIP_DEFLATED,
            ) as archive:
                for name, data in files.items():
                    archive.writestr(name, data)

        verify_export(target)

    except Exception:
        if created:
            target.unlink(missing_ok=True)
        raise

    return {
        "path": str(target),
        "size": target.stat().st_size,
        "entries": len(entries),
        "payments": len(payments),
        "original_documents": len(originals),
        "quality_issues": analytics["quality"]["issue_count"],
        "integrity_verified": True,
        "encrypted": False,
        "tax_return_ready": False,
    }


def verify_export(path):
    with zipfile.ZipFile(path, "r") as archive:
        infos = archive.infolist()

        if len(infos) > MAX_EXPORT_ROWS + 20:
            raise ValueError("Archive entry limit exceeded")

        if sum(item.file_size for item in infos) > MAX_EXPORT_BYTES:
            raise ValueError("Archive size limit exceeded")

        names = archive.namelist()

        if len(names) != len(set(names)):
            raise ValueError("Duplicate archive paths")

        for name in names:
            parts = name.split("/")

            if (
                name.startswith("/")
                or "\\" in name
                or ":" in name
                or any(part in {"", ".", ".."} for part in parts)
            ):
                raise ValueError("Unsafe archive path")

        manifest = json.loads(archive.read("manifest.json"))

        expected = {item["path"] for item in manifest["files"]}

        if expected != (set(names) - {"manifest.json"}):
            raise RuntimeError("Manifest mismatch")

        for item in manifest["files"]:
            data = archive.read(item["path"])

            if len(data) != item["size"]:
                raise RuntimeError("File size mismatch")

            if hashlib.sha256(data).hexdigest() != item["sha256"]:
                raise RuntimeError("Checksum mismatch")

    return True
