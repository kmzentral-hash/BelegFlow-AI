import calendar
from collections import defaultdict
from datetime import date

from .database import connection
from .finance_ledger import (
    from_cents,
    initialize_ledger,
    validate_date,
)


def period_bounds(year, month=None, quarter=None):
    if type(year) is not int or not 2000 <= year <= 2100:
        raise ValueError("Invalid year")

    if month is not None and quarter is not None:
        raise ValueError("Choose month or quarter")

    if month is not None:
        if type(month) is not int or not 1 <= month <= 12:
            raise ValueError("Invalid month")

        first = month
        last = month

    elif quarter is not None:
        if type(quarter) is not int or not 1 <= quarter <= 4:
            raise ValueError("Invalid quarter")

        first = (quarter - 1) * 3 + 1
        last = first + 2

    else:
        first = 1
        last = 12

    return (
        date(year, first, 1).isoformat(),
        date(
            year,
            last,
            calendar.monthrange(year, last)[1],
        ).isoformat(),
    )


def month_keys(date_from, date_to):
    start = date.fromisoformat(date_from)
    end = date.fromisoformat(date_to)

    year, month = start.year, start.month
    result = []

    while (year, month) <= (end.year, end.month):
        result.append(f"{year:04d}-{month:02d}")

        month += 1

        if month == 13:
            year += 1
            month = 1

        if len(result) > 120:
            raise ValueError("Reporting period too large")

    return result


def finance_analytics(
    db_path,
    password,
    date_from,
    date_to,
):
    validate_date(date_from)
    validate_date(date_to)

    if date_from > date_to:
        raise ValueError("Invalid reporting period")

    months = month_keys(date_from, date_to)

    initialize_ledger(db_path, password)

    totals: defaultdict[str, int] = defaultdict(int)
    categories: defaultdict[str, defaultdict[str, int]] = defaultdict(
        lambda: defaultdict(int)
    )
    monthly: dict[str, defaultdict[str, int]] = {
        month: defaultdict(int) for month in months
    }

    invoice_totals: defaultdict[str, int] = defaultdict(int)
    outstanding: defaultdict[str, int] = defaultdict(int)
    issues = []

    with connection(db_path, password) as con:
        con.execute("BEGIN")

        entries = con.execute(
            """
            SELECT e.id, e.document_id,
                   e.review_version, e.direction,
                   e.booking_date, e.category,
                   e.net_cents, e.tax_cents,
                   e.gross_cents,
                   s.status, s.version
            FROM finance_entries e
            LEFT JOIN finance_cancellations c
                ON c.entry_id = e.id
            LEFT JOIN invoice_review_state s
                ON s.document_id = e.document_id
            WHERE c.entry_id IS NULL
            """
        ).fetchall()

        payments = con.execute(
            """
            SELECT p.entry_id,
                   p.payment_date,
                   p.amount_cents
            FROM finance_payments p
            JOIN finance_entries e
                ON e.id = p.entry_id
            LEFT JOIN finance_cancellations c
                ON c.entry_id = e.id
            WHERE c.entry_id IS NULL
              AND p.payment_date <= ?
            """,
            (date_to,),
        ).fetchall()

    entry_map = {row[0]: row for row in entries}

    paid_until: defaultdict[str, int] = defaultdict(int)
    period_entries = set()

    for entry_id, payment_date, amount in payments:
        entry = entry_map[entry_id]
        direction = entry[3]
        category = entry[5]

        paid_until[entry_id] += amount

        if not date_from <= payment_date <= date_to:
            continue

        period_entries.add(entry_id)

        totals[direction] += amount
        categories[category][direction] += amount
        monthly[payment_date[:7]][direction] += amount

    for row in entries:
        (
            entry_id,
            document_id,
            version,
            direction,
            booking_date,
            category,
            net,
            tax,
            gross,
            review_status,
            current_version,
        ) = row

        current = review_status == "approved" and current_version == version

        paid = paid_until[entry_id]
        open_amount = gross - paid

        if (
            date_from <= booking_date <= date_to
            or entry_id in period_entries
            or (booking_date <= date_to and open_amount > 0)
        ) and not current:
            issues.append(
                {
                    "entry_id": entry_id,
                    "document_id": document_id,
                    "issue": "review_outdated_or_revoked",
                }
            )

        if booking_date <= date_to and open_amount > 0:
            outstanding[direction] += open_amount
            outstanding[f"{direction}_count"] += 1

        if not date_from <= booking_date <= date_to:
            continue

        if not current:
            invoice_totals["excluded_count"] += 1
            continue

        invoice_totals[f"{direction}_net"] += net
        invoice_totals[f"{direction}_tax"] += tax
        invoice_totals[f"{direction}_gross"] += gross
        invoice_totals[f"{direction}_count"] += 1

    def cash_values(values):
        income = values["income"]
        expenses = values["expense"]

        return {
            "income": from_cents(income),
            "expenses": from_cents(expenses),
            "cash_balance": from_cents(income - expenses),
        }

    return {
        "date_from": date_from,
        "date_to": date_to,
        "currency": "EUR",
        "cash_flow": cash_values(totals),
        "monthly": [
            {
                "month": month,
                **cash_values(values),
            }
            for month, values in monthly.items()
        ],
        "categories": [
            {
                "category": category,
                **cash_values(values),
            }
            for category, values in sorted(categories.items())
        ],
        "outstanding": {
            "as_of": date_to,
            "receivables": from_cents(outstanding["income"]),
            "payables": from_cents(outstanding["expense"]),
            "receivables_count": outstanding["income_count"],
            "payables_count": outstanding["expense_count"],
        },
        "invoice_tax_overview": {
            "income_net": from_cents(invoice_totals["income_net"]),
            "income_invoice_tax": from_cents(invoice_totals["income_tax"]),
            "income_gross": from_cents(invoice_totals["income_gross"]),
            "expense_net": from_cents(invoice_totals["expense_net"]),
            "expense_invoice_tax": from_cents(invoice_totals["expense_tax"]),
            "expense_gross": from_cents(invoice_totals["expense_gross"]),
            "arithmetic_tax_difference": from_cents(
                invoice_totals["income_tax"] - invoice_totals["expense_tax"]
            ),
            "excluded_invoice_count": invoice_totals["excluded_count"],
            "basis": "current_reviewed_invoice_amounts",
            "tax_liability_verified": False,
        },
        "quality": {
            "issues": issues,
            "issue_count": len(issues),
            "manual_review_required": bool(issues),
        },
        "basis": "manually_recorded_financial_data",
        "historical_snapshot": False,
        "tax_return_ready": False,
    }


def monthly_report(db_path, password, year, month):
    start, end = period_bounds(year, month=month)

    return finance_analytics(db_path, password, start, end)


def quarterly_report(db_path, password, year, quarter):
    start, end = period_bounds(year, quarter=quarter)

    return finance_analytics(db_path, password, start, end)


def annual_report(db_path, password, year):
    start, end = period_bounds(year)

    return finance_analytics(db_path, password, start, end)
