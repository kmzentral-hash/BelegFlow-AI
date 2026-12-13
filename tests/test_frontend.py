import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

import belegflow.main as server

ROOT = Path(__file__).resolve().parents[1]

FRONTEND = ROOT / "belegflow" / "frontend"


class FrontendTests(unittest.TestCase):
    def test_javascript_syntax(self):
        executable = shutil.which("node")

        if executable is None:
            self.fail("Node.js executable unavailable")

        node_path = Path(executable).resolve(strict=True)

        if not node_path.is_file():
            self.fail("Invalid Node.js executable")

        paths = sorted(FRONTEND.rglob("*.js"))

        self.assertGreaterEqual(len(paths), 10)

        for path in paths:
            with self.subTest(file=path.name):
                # Validated absolute Node path and fixed arguments.
                result = subprocess.run(  # noqa: S603
                    [
                        str(node_path),
                        "--input-type=module",
                        "--check",
                    ],
                    input=path.read_bytes(),
                    capture_output=True,
                    timeout=30,
                )

                self.assertEqual(
                    result.returncode,
                    0,
                    result.stderr.decode(
                        "utf-8",
                        errors="replace",
                    ),
                )

    def test_static_resources(self):
        files = {
            "/ui/": "BelegFlow",
            "/ui/app.js": "render",
            "/ui/api.js": "restoreSession",
            "/ui/documents.js": "renderDocuments",
            "/ui/analysis_view.js": "renderAnalysis",
            "/ui/assistant_view.js": "renderAssistant",
            "/ui/review_view.js": "renderReviews",
            "/ui/finance_view.js": "renderFinance",
            "/ui/accounting_view.js": "renderAccounting",
            "/ui/export_view.js": "renderExport",
            "/ui/settings_view.js": "renderSettings",
            "/ui/styles.css": "system-panel",
        }

        with (
            TemporaryDirectory(prefix="belegflow-static-test-") as directory,
            patch.object(server, "DB_PATH", Path(directory) / "static-test.db"),
            TestClient(server.app, base_url="http://127.0.0.1:8765") as client,
        ):
            for path, marker in files.items():
                with self.subTest(path=path):
                    response = client.get(path)

                    self.assertEqual(
                        response.status_code,
                        200,
                    )

                    self.assertIn(
                        marker,
                        response.text,
                    )

    def test_session_bootstrap(self):
        source = (FRONTEND / "app.js").read_text(encoding="utf-8-sig")

        self.assertIn(
            "await restoreSession()",
            source,
        )

    def test_no_persistent_token_storage(self):
        source = (FRONTEND / "api.js").read_text(encoding="utf-8-sig")

        self.assertNotIn(
            "localStorage.setItem",
            source,
        )

        self.assertNotIn(
            "sessionStorage.setItem",
            source,
        )


if __name__ == "__main__":
    unittest.main()
