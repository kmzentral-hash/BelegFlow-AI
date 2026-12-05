import ast
import re
import unittest
from pathlib import Path

from belegflow.main import app

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "belegflow"
FRONTEND = PACKAGE / "frontend"


class ArchitectureTests(unittest.TestCase):
    def test_python_syntax(self):
        paths = sorted(PACKAGE.rglob("*.py"))

        self.assertGreater(len(paths), 0)

        for path in paths:
            with self.subTest(file=path.name):
                ast.parse(
                    path.read_text(encoding="utf-8-sig"),
                    filename=str(path),
                )

    def test_required_api_endpoints(self):
        required = {
            ("post", "/api/chat"),
            ("get", "/api/documents"),
            ("post", "/api/documents"),
            ("get", "/api/documents/{document_id}"),
            ("post", "/api/documents/{document_id}/analyze"),
            ("get", "/api/documents/{document_id}/knowledge"),
            ("get", "/api/finance/summary"),
            ("get", "/api/health"),
            ("post", "/api/lock"),
            ("post", "/api/search"),
            ("post", "/api/setup/create"),
            ("get", "/api/setup/status"),
            ("post", "/api/unlock"),
            ("get", "/api/v2/accounting/accounts"),
            ("post", "/api/v2/accounting/accounts"),
            ("post", "/api/v2/accounting/entries/{entry_id}/assign"),
            ("get", "/api/v2/accounting/entries/{entry_id}/history"),
            ("get", "/api/v2/accounting/entries/{entry_id}/suggestions"),
            ("post", "/api/v2/chat"),
            ("post", "/api/v2/datev/entries/{entry_id}/prepare"),
            ("post", "/api/v2/datev/export"),
            ("get", "/api/v2/datev/preview"),
            ("post", "/api/v2/export/package"),
            ("get", "/api/v2/finance/analytics"),
            ("get", "/api/v2/finance/entries"),
            ("post", "/api/v2/finance/entries"),
            ("get", "/api/v2/finance/entries/{entry_id}"),
            ("post", "/api/v2/finance/entries/{entry_id}/cancel"),
            ("post", "/api/v2/finance/entries/{entry_id}/payments"),
            ("get", "/api/v2/reviews/{document_id}"),
            ("post", "/api/v2/reviews/{document_id}/approve"),
            ("get", "/api/v2/reviews/{document_id}/history"),
            ("post", "/api/v2/reviews/{document_id}/revoke"),
            ("get", "/api/v2/session/status"),
            ("get", "/api/v2/sessions"),
            ("post", "/api/v2/sessions"),
            ("delete", "/api/v2/sessions/{session_id}"),
            ("get", "/api/v2/sessions/{session_id}"),
            ("get", "/api/v2/system/status"),
        }

        paths = app.openapi()["paths"]

        for method, route in sorted(required):
            with self.subTest(
                method=method,
                route=route,
            ):
                self.assertIn(
                    method,
                    paths.get(route, {}),
                )

    def test_navigation_handlers(self):
        html = (FRONTEND / "index.html").read_text(encoding="utf-8-sig")

        javascript = (FRONTEND / "app.js").read_text(encoding="utf-8-sig")

        views = set(
            re.findall(
                r'data-view=["\']([^"\']+)["\']',
                html,
            )
        )

        required = {
            "dashboard",
            "documents",
            "assistant",
            "reviews",
            "finance",
            "accounting",
            "export",
            "settings",
        }

        self.assertTrue(required.issubset(views))

        for view in sorted(required):
            with self.subTest(view=view):
                self.assertRegex(
                    javascript,
                    r'currentView\s*===\s*["\']' + re.escape(view) + r'["\']',
                )

    def test_javascript_module_dependencies(self):
        for path in sorted(FRONTEND.rglob("*.js")):
            source = path.read_text(encoding="utf-8-sig")

            imports = re.findall(
                r"(?:from\s*|import\s*)"
                r'["\'](\.[^"\']+)["\']',
                source,
            )

            for dependency in imports:
                with self.subTest(
                    file=path.name,
                    dependency=dependency,
                ):
                    target = (path.parent / dependency).resolve()

                    self.assertTrue(target.is_relative_to(FRONTEND.resolve()))

                    self.assertTrue(
                        target.is_file(),
                        f"Missing module: {dependency}",
                    )


if __name__ == "__main__":
    unittest.main()
