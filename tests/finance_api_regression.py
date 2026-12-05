import json
import secrets
import sys
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient

from belegflow.database import connection, initialize
from belegflow.finance_api import create_finance_router
from belegflow.invoice_analysis import (
    InvoiceData,
    validate_invoice,
)
from belegflow.knowledge import initialize_knowledge
from belegflow.operation_lock import AI_LOCK
from belegflow.vault import import_document


def require_check(condition, message):
    if not condition:
        raise AssertionError(message())


def run_tests():
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        db = root / "finance_api_regression.db"

        password = secrets.token_hex(32)
        token = secrets.token_hex(32)

        today = date.today().isoformat()

        initialize(db, password)
        initialize_knowledge(db, password)

        def require_session(request: Request):
            authorization = request.headers.get("authorization")

            if authorization != f"Bearer {token}":
                raise HTTPException(401, "Unauthorized")

            return password

        app = FastAPI()

        app.include_router(create_finance_router(db, require_session))

        headers = {"Authorization": f"Bearer {token}"}

        with TestClient(app) as client:

            def check(response, status):
                require_check(
                    response.status_code == status,
                    lambda: (
                        f"Expected {status}, received {response.status_code}: {response.text}"
                    ),
                )

                return response.json()

            def get(path, params=None):
                return client.get(
                    path,
                    headers=headers,
                    params=params,
                )

            def post(path, payload):
                return client.post(
                    path,
                    headers=headers,
                    json=payload,
                )

            check(
                client.get("/api/v2/finance/entries"),
                401,
            )

            print("Unauthorized access: PASS")

            def create_fixture(number):
                source = root / f"{number}.txt"

                source.write_text(
                    f"SYNTHETIC INVOICE {number}",
                    encoding="utf-8",
                )

                doc_id = import_document(db, password, source)["id"]

                invoice = InvoiceData.model_validate(
                    {
                        "document_type": "invoice",
                        "supplier": "Musterfirma GmbH",
                        "customer": "Testkunde",
                        "invoice_number": number,
                        "invoice_date": today,
                        "due_date": None,
                        "currency": "EUR",
                        "net_amount": "100.00",
                        "tax_amount": "19.00",
                        "gross_amount": "119.00",
                        "tax_rate": "19",
                        "category": "Software",
                        "payment_status": "unknown",
                    }
                )

                with connection(db, password) as con:
                    con.execute(
                        """
                        INSERT INTO document_knowledge (
                            document_id,
                            extracted_text,
                            invoice_json,
                            validation_json,
                            analysis_model
                        )
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            doc_id,
                            f"Synthetic invoice {number}",
                            invoice.model_dump_json(),
                            json.dumps(validate_invoice(invoice)),
                            "synthetic-regression",
                        ),
                    )

                    con.execute(
                        """
                        INSERT INTO processing_status
                            (document_id, status)
                        VALUES (?, 'review_required')
                        """,
                        (doc_id,),
                    )

                return doc_id

            doc_id = create_fixture("REG-001")

            review_url = f"/api/v2/reviews/{doc_id}"

            approval = {
                "corrected_data": {},
                "review_note": "Synthetic review",
                "confirmed": True,
            }

            check(
                post(
                    review_url + "/approve",
                    {**approval, "confirmed": False},
                ),
                422,
            )

            print("Explicit approval confirmation: PASS")

            check(
                post(
                    review_url + "/approve",
                    {
                        **approval,
                        "corrected_data": {"gross_amount": "120.00"},
                    },
                ),
                422,
            )

            print("Invalid invoice amount rejection: PASS")

            check(
                post(review_url + "/approve", approval),
                200,
            )

            review = check(get(review_url), 200)

            require_check(
                review["status"] == "approved",
                lambda: "Finance regression check failed at original line 183",
            )

            print("Invoice approval API: PASS")

            history = check(
                get(review_url + "/history"),
                200,
            )

            require_check(
                len(history["history"]) == 1,
                lambda: "Finance regression check failed at original line 192",
            )

            print("Review history API: PASS")

            entry_payload = {
                "document_id": doc_id,
                "direction": "expense",
                "booking_date": today,
                "category": "Software",
                "confirmed": True,
            }

            entries_url = "/api/v2/finance/entries"

            check(
                post(
                    entries_url,
                    {
                        **entry_payload,
                        "confirmed": "true",
                    },
                ),
                422,
            )

            print("Strict confirmation validation: PASS")

            entry = check(
                post(entries_url, entry_payload),
                201,
            )

            require_check(
                entry["status"] == "open",
                lambda: "Finance regression check failed at original line 224",
            )

            entry_id = entry["id"]

            entry_url = f"{entries_url}/{entry_id}"

            print("Finance entry creation: PASS")

            check(
                post(entries_url, entry_payload),
                422,
            )

            print("Duplicate entry protection: PASS")

            payment_url = entry_url + "/payments"

            payment = {
                "amount": "50.00",
                "payment_date": today,
                "reference": "REG-PAY-001",
                "confirmed": True,
            }

            check(
                post(
                    payment_url,
                    {**payment, "confirmed": False},
                ),
                422,
            )

            print("Unconfirmed payment protection: PASS")

            check(post(payment_url, payment), 200)

            current = check(get(entry_url), 200)

            require_check(
                current["status"] == "partially_paid",
                lambda: "Finance regression check failed at original line 262",
            )
            require_check(
                current["open_amount"] == "69.00",
                lambda: "Finance regression check failed at original line 263",
            )

            print("Partial payment: PASS")

            check(post(payment_url, payment), 422)

            print("Duplicate payment protection: PASS")

            check(
                post(
                    payment_url,
                    {
                        **payment,
                        "amount": "70.00",
                        "reference": "REG-OVERPAY",
                    },
                ),
                422,
            )

            print("Overpayment protection: PASS")

            check(
                post(
                    payment_url,
                    {
                        **payment,
                        "amount": "69.00",
                        "reference": "REG-PAY-002",
                    },
                ),
                200,
            )

            current = check(get(entry_url), 200)

            require_check(
                current["status"] == "paid",
                lambda: "Finance regression check failed at original line 299",
            )
            require_check(
                current["paid_amount"] == "119.00",
                lambda: "Finance regression check failed at original line 300",
            )
            require_check(
                current["open_amount"] == "0.00",
                lambda: "Finance regression check failed at original line 301",
            )

            print("Complete payment: PASS")

            check(
                post(
                    entry_url + "/cancel",
                    {
                        "reason": "Paid entry test",
                        "confirmed": True,
                    },
                ),
                422,
            )

            print("Paid entry cancellation protection: PASS")

            analytics_url = "/api/v2/finance/analytics"

            period = {
                "date_from": today,
                "date_to": today,
            }

            report = check(
                get(analytics_url, period),
                200,
            )

            require_check(
                report["cash_flow"]["expenses"] == "119.00",
                lambda: "Finance regression check failed at original line 330",
            )
            require_check(
                report["cash_flow"]["cash_balance"] == "-119.00",
                lambda: "Finance regression check failed at original line 331",
            )
            require_check(
                report["tax_return_ready"] is False,
                lambda: "Finance regression check failed at original line 332",
            )

            print("Finance analytics consistency: PASS")

            second_id = create_fixture("REG-002")

            check(
                post(
                    f"/api/v2/reviews/{second_id}/approve",
                    approval,
                ),
                200,
            )

            second_entry = check(
                post(
                    entries_url,
                    {
                        **entry_payload,
                        "document_id": second_id,
                    },
                ),
                201,
            )

            second_url = f"{entries_url}/{second_entry['id']}"

            check(
                post(
                    second_url + "/cancel",
                    {
                        "reason": "Unpaid cancellation test",
                        "confirmed": True,
                    },
                ),
                200,
            )

            cancelled = check(
                get(second_url),
                200,
            )

            require_check(
                cancelled["status"] == "cancelled",
                lambda: "Finance regression check failed at original line 375",
            )

            print("Unpaid entry cancellation: PASS")

            check(
                post(
                    review_url + "/revoke",
                    {"confirmed": True},
                ),
                200,
            )

            review = check(
                get(review_url),
                200,
            )

            require_check(
                review["status"] == "revoked",
                lambda: "Finance regression check failed at original line 392",
            )

            current = check(
                get(entry_url),
                200,
            )

            require_check(
                current["review_current"] is False,
                lambda: "Finance regression check failed at original line 399",
            )
            require_check(
                current["paid_amount"] == "119.00",
                lambda: "Finance regression check failed at original line 400",
            )

            print("Revocation and payment preservation: PASS")

            report = check(
                get(analytics_url, period),
                200,
            )

            require_check(
                report["quality"]["issue_count"] == 1,
                lambda: "Finance regression check failed at original line 409",
            )

            require_check(
                report["invoice_tax_overview"]["excluded_invoice_count"] == 1,
                lambda: "Finance regression check failed at original line 411",
            )

            require_check(
                report["cash_flow"]["expenses"] == "119.00",
                lambda: "Finance regression check failed at original line 413",
            )

            print("Quality warning propagation: PASS")

            require_check(
                AI_LOCK.acquire(blocking=False),
                lambda: "Finance regression check failed at original line 417",
            )

            try:
                check(get(entries_url), 409)
            finally:
                AI_LOCK.release()

            print("Concurrent operation protection: PASS")

            check(get(entries_url), 200)

            print("Operation lock recovery: PASS")

            check(
                get(
                    analytics_url,
                    {
                        "date_from": "2026-12-31",
                        "date_to": "2026-01-01",
                    },
                ),
                422,
            )

            print("Invalid reporting period rejection: PASS")

            require_check(
                not db.read_bytes().startswith(b"SQLite format 3"),
                lambda: "Finance regression check failed at original line 443",
            )

            require_check(
                b"SYNTHETIC INVOICE REG-001" not in db.read_bytes(),
                lambda: "Finance regression check failed at original line 445",
            )

            print("Encrypted regression database: PASS")

    print("M6.1A FINANCE API REGRESSION: ALL TESTS PASSED")


if __name__ == "__main__":
    run_tests()
