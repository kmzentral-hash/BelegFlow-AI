import re
import secrets
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from fastapi.testclient import TestClient
from docx import Document
from openpyxl import Workbook
from PIL import Image

from belegflow.document_parser import SUPPORTED_EXTENSIONS, extract_text
import belegflow.main as server
from belegflow.main import validate_format
from belegflow.vault import ALLOWED_EXTENSIONS

ORIGIN = "http://127.0.0.1:8765"
BROWSER_HEADERS = {
    "Origin": ORIGIN,
    "X-BelegFlow-Browser": "1",
}


def office_archive(document_path):
    output = BytesIO()
    with ZipFile(output, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr(document_path, "<document/>")
    return output.getvalue()


def supported_samples():
    return {
        ".pdf": b"%PDF-1.7\n",
        ".png": b"\x89PNG\r\n\x1a\n",
        ".jpg": b"\xff\xd8\xff",
        ".jpeg": b"\xff\xd8\xff",
        ".tiff": b"II*\x00",
        ".tif": b"MM\x00*",
        ".webp": b"RIFF\x00\x00\x00\x00WEBP",
        ".docx": office_archive("word/document.xml"),
        ".xlsx": office_archive("xl/workbook.xml"),
        ".xml": b"<invoice>synthetic</invoice>",
        ".txt": b"Synthetic text",
        ".csv": b"header\nvalue\n",
    }


class UploadFormatTests(unittest.TestCase):
    def test_ui_parser_and_importer_share_supported_extensions(self):
        frontend = (
            Path(__file__).resolve().parents[1]
            / "belegflow"
            / "frontend"
            / "documents.js"
        ).read_text(encoding="utf-8")
        declaration = re.search(
            r"const SUPPORTED_EXTENSIONS = \[(.*?)\];",
            frontend,
            re.DOTALL,
        )
        self.assertIsNotNone(declaration)
        ui_extensions = set(re.findall(r'"(\.[a-z]+)"', declaration.group(1)))

        self.assertEqual(ALLOWED_EXTENSIONS, SUPPORTED_EXTENSIONS)
        self.assertEqual(ui_extensions, SUPPORTED_EXTENSIONS)

    def test_validator_accepts_each_supported_format(self):
        samples = supported_samples()

        self.assertEqual(set(samples), SUPPORTED_EXTENSIONS)
        for extension, content in samples.items():
            with self.subTest(extension=extension):
                self.assertTrue(validate_format("sample" + extension, content))

    def test_validator_rejects_mismatched_or_unsafe_formats(self):
        docx = office_archive("word/document.xml")
        unsafe_xml = (
            b"<!DOCTYPE doc [<!ENTITY secret SYSTEM "
            b'"file:///private-data">]><doc>&secret;</doc>'
        )

        invalid = {
            "sample.odt": b"PK\x03\x04",
            "sample.ods": b"PK\x03\x04",
            "sample.docx": b"not a zip archive",
            "sample.xlsx": docx,
            "sample.xml": unsafe_xml,
            "sample.webp": b"RIFF\x00\x00\x00\x00NOPE",
            "sample.tiff": b"not a tiff",
        }
        for filename, content in invalid.items():
            with self.subTest(filename=filename):
                self.assertFalse(validate_format(filename, content))

    def test_ooxml_formats_are_extractable_after_import_validation(self):
        docx_output = BytesIO()
        document = Document()
        document.add_paragraph("Synthetic DOCX invoice")
        document.save(docx_output)

        xlsx_output = BytesIO()
        workbook = Workbook()
        workbook.active["A1"] = "Synthetic XLSX invoice"
        workbook.save(xlsx_output)
        workbook.close()

        for extension, content, expected in (
            (".docx", docx_output.getvalue(), "Synthetic DOCX invoice"),
            (".xlsx", xlsx_output.getvalue(), "Synthetic XLSX invoice"),
        ):
            with self.subTest(extension=extension):
                self.assertTrue(validate_format("sample" + extension, content))
                self.assertIn(expected, extract_text("sample" + extension, content))

    def test_tiff_and_webp_use_local_ocr_parser(self):
        image_formats = (
            (".tiff", "TIFF"),
            (".tif", "TIFF"),
            (".webp", "WEBP"),
        )
        for extension, image_format in image_formats:
            output = BytesIO()
            Image.new("RGB", (2, 2), "white").save(output, format=image_format)
            content = output.getvalue()
            with (
                self.subTest(extension=extension),
                patch(
                    "belegflow.document_parser.ocr_image",
                    return_value="synthetic OCR",
                ),
            ):
                self.assertTrue(validate_format("sample" + extension, content))
                self.assertEqual(
                    extract_text("sample" + extension, content),
                    "synthetic OCR",
                )


class DocumentUploadAPITests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = Path(self.temp.name) / "upload-test.db"
        self.password = secrets.token_hex(32)

        for item in (
            patch.object(server, "DB_PATH", self.database),
            patch.object(server, "SESSION", {}),
            patch.object(server, "LAST_ATTEMPT", 0.0),
        ):
            item.start()
            self.addCleanup(item.stop)

        self.client = TestClient(server.app, base_url=ORIGIN)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        self.addCleanup(self.client.close)

        login = self.client.post(
            "/api/setup/create",
            headers=BROWSER_HEADERS,
            json={
                "password": self.password,
                "password_confirm": self.password,
            },
        )
        self.assertEqual(login.status_code, 201, login.text)

    def test_public_upload_accepts_supported_formats_and_rejects_odt(self):
        uploaded_content = set()
        for extension, content in supported_samples().items():
            with self.subTest(extension=extension):
                response = self.client.post(
                    "/api/documents",
                    headers={
                        **BROWSER_HEADERS,
                        "Content-Type": "application/octet-stream",
                        "X-Filename": "synthetic" + extension,
                    },
                    content=content,
                )
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(
                    response.json()["duplicate"],
                    content in uploaded_content,
                )
                uploaded_content.add(content)

        rejected = self.client.post(
            "/api/documents",
            headers={
                **BROWSER_HEADERS,
                "Content-Type": "application/octet-stream",
                "X-Filename": "unsupported.odt",
            },
            content=b"PK\x03\x04",
        )
        self.assertEqual(rejected.status_code, 415)

        listing = self.client.get("/api/documents", headers=BROWSER_HEADERS)
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(len(listing.json()["documents"]), len(uploaded_content))


if __name__ == "__main__":
    unittest.main()
