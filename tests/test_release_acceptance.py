import json
import secrets
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from belegflow.database import initialize, connection
from belegflow.password_manager import (
    rotate_password,
    verify_database,
    checksum,
)
from belegflow.recovery_manager import (
    create_backup,
    restore_backup,
)
from belegflow.export_engine import verify_export


class ReleaseAcceptanceTests(unittest.TestCase):

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.db = self.root / "synthetic.db"
        self.password = secrets.token_hex(24)

        initialize(self.db, self.password)

        with connection(self.db, self.password) as con:
            con.execute(
                "CREATE TABLE acceptance_test (value TEXT)"
            )

            con.execute(
                "INSERT INTO acceptance_test VALUES (?)",
                ("synthetic content",),
            )

    def assert_content(self, password):
        with connection(self.db, password) as con:
            self.assertEqual(
                con.execute(
                    "SELECT value FROM acceptance_test"
                ).fetchone(),
                ("synthetic content",),
            )

    def test_password_rotation(self):
        new = "Synthetic-New-Acceptance-2026"

        backup = rotate_password(
            self.db,
            self.password,
            new,
            new,
        )

        verify_database(backup, self.password)
        verify_database(self.db, new)

        self.assert_content(new)

        with self.assertRaises(Exception):
            with connection(self.db, self.password):
                pass

    def test_recovery_missing_database(self):
        original_hash = checksum(self.db)

        backup = create_backup(
            self.db,
            self.root / "backup",
            self.password,
        )

        self.db.unlink()

        restore_backup(
            self.db,
            backup,
            self.password,
            confirmed=True,
        )

        self.assertEqual(
            checksum(self.db),
            original_hash,
        )

        self.assert_content(self.password)

    def test_recovery_damaged_database(self):
        backup = create_backup(
            self.db,
            self.root / "backup",
            self.password,
        )

        self.db.write_bytes(b"synthetic damaged database")

        damaged_hash = checksum(self.db)

        archive = restore_backup(
            self.db,
            backup,
            self.password,
            confirmed=True,
        )

        self.assertIsNotNone(archive)

        self.assertEqual(
            checksum(archive),
            damaged_hash,
        )

        self.assert_content(self.password)

    def test_reject_corrupt_backup(self):
        backup = create_backup(
            self.db,
            self.root / "backup",
            self.password,
        )

        original_hash = checksum(self.db)

        with (backup / "belegflow.db").open("ab") as handle:
            handle.write(b"synthetic corruption")

        with self.assertRaises(RuntimeError):
            restore_backup(
                self.db,
                backup,
                self.password,
                confirmed=True,
            )

        self.assertEqual(
            checksum(self.db),
            original_hash,
        )

    def test_export_package(self):
        from belegflow.export_engine import create_export

        output = self.root / "exports"
        output.mkdir()

        create_export(
            self.db,
            self.password,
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

            required = {
                "Finanzregister.csv",
                "Zahlungen.csv",
                "Finanzbericht.xlsx",
                "Finanzbericht.pdf",
                "Finanzanalyse.json",
                "manifest.json",
                "README.txt",
            }

            self.assertTrue(
                required <= set(package.namelist())
            )

            self.assertTrue(
                package.read("Finanzbericht.pdf")
                .startswith(b"%PDF-")
            )

            self.assertTrue(
                package.read("Finanzbericht.xlsx")
                .startswith(b"PK")
            )

            manifest = json.loads(
                package.read("manifest.json")
            )

            self.assertFalse(manifest["encrypted"])
            self.assertFalse(manifest["tax_return_ready"])


if __name__ == "__main__":
    unittest.main()
