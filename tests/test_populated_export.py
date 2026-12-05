import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from unittest.mock import patch

from belegflow.database import initialize
from belegflow.vault import import_document
from belegflow.knowledge import process_document
from belegflow.invoice_analysis import InvoiceData, validate_invoice
from belegflow.invoice_review import approve_invoice
from belegflow.finance_ledger import create_entry, record_payment
from belegflow.export_engine import create_export, verify_export


class PopulatedExportTest(unittest.TestCase):

    def test_complete_export_with_payment(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            db = root / "synthetic.db"
            password = "Synthetic-Release-Test-2026"

            initialize(db, password)

            source = root / "TEST-001.txt"
            source.write_text(
                "Synthetic invoice TEST-001\n"
                "Net: 100.00 EUR\n"
                "Tax: 19.00 EUR\n"
                "Gross: 119.00 EUR",
                encoding="utf-8",
            )

            document_id = import_document(
                db, password, source
            )["id"]

            invoice = {
                "document_type": "invoice",
                "supplier": "Synthetic Test GmbH",
                "customer": "Synthetic Customer",
                "invoice_number": "TEST-001",
                "invoice_date": "2026-01-10",
                "due_date": "2026-01-20",
                "currency": "EUR",
                "net_amount": "100.00",
                "tax_amount": "19.00",
                "gross_amount": "119.00",
                "tax_rate": "19",
                "category": "Software",
                "payment_status": "unknown",
            }

            validation = validate_invoice(
                InvoiceData.model_validate(invoice)
            )

            analysis = {
                "invoice": invoice,
                "validation": validation,
                "model": "synthetic-test-model",
            }

            with patch(
                "belegflow.knowledge.analyze_document",
                return_value=analysis,
            ), patch(
                "belegflow.knowledge.embed",
                return_value=[1.0, 0.0, 0.0],
            ):
                process_document(db, password, document_id)

            approve_invoice(
                db,
                password,
                document_id,
                invoice,
                "Synthetic release acceptance",
                confirmed=True,
            )

            entry = create_entry(
                db,
                password,
                document_id,
                "expense",
                "2026-01-10",
                category="Software",
                confirmed=True,
            )

            record_payment(
                db,
                password,
                entry["id"],
                "119.00",
                "2026-01-15",
                "TEST-PAYMENT-001",
                confirmed=True,
            )

            output = root / "export"
            output.mkdir()

            create_export(
                db,
                password,
                "2026-01-01",
                "2026-12-31",
                output,
                confirmed=True,
            )

            archives = list(output.glob("*.zip"))
            self.assertEqual(len(archives), 1)

            verify_export(archives[0])

            with ZipFile(archives[0]) as package:
                self.assertIsNone(package.testzip())

                manifest = json.loads(
                    package.read("manifest.json")
                )

                self.assertEqual(manifest["entries"], 1)
                self.assertEqual(manifest["payments"], 1)
                self.assertEqual(
                    manifest["original_documents"], 1
                )

                analytics = json.loads(
                    package.read("Finanzanalyse.json")
                )

                self.assertEqual(
                    analytics["cash_flow"]["expenses"],
                    "119.00",
                )

                originals = [
                    name for name in package.namelist()
                    if name.startswith("Originalbelege/")
                ]

                self.assertEqual(len(originals), 1)
                self.assertEqual(
                    package.read(originals[0]),
                    source.read_bytes(),
                )

                self.assertFalse(manifest["tax_return_ready"])


if __name__ == "__main__":
    unittest.main()
