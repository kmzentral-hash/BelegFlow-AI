import secrets
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

import belegflow.main as server

ORIGIN = "http://127.0.0.1:8765"

BROWSER = {
    "Origin": ORIGIN,
    "X-BelegFlow-Browser": "1",
}

STATUS_ROUTE = "/api/v2/session/status"


class SecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.password = secrets.token_hex(32)

        self.db = Path(self.temp.name) / "synthetic_test.db"

        patches = [
            patch.object(server, "DB_PATH", self.db),
            patch.object(server, "SESSION", {}),
            patch.object(server, "LAST_ATTEMPT", 0.0),
        ]

        for item in patches:
            item.start()
            self.addCleanup(item.stop)

        self.client = TestClient(
            server.app,
            base_url=ORIGIN,
        )
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

        self.addCleanup(self.client.close)

    def login(self):
        schema = server.app.openapi()

        reference = schema["paths"]["/api/setup/create"]["post"]["requestBody"][
            "content"
        ]["application/json"]["schema"]["$ref"]

        model = reference.rsplit("/", 1)[-1]

        properties = schema["components"]["schemas"][model]["properties"]

        payload = {}

        for field in properties:
            if "password" in field.lower():
                payload[field] = self.password

        self.assertIn("password", payload)

        response = self.client.post(
            "/api/setup/create",
            headers=BROWSER,
            json=payload,
        )

        self.assertEqual(
            response.status_code,
            201,
        )

        return response

    def test_protected_read_endpoints(self):
        identifier = "00000000-0000-0000-0000-000000000001"

        routes = [
            "/api/documents",
            f"/api/documents/{identifier}",
            f"/api/documents/{identifier}/knowledge",
            "/api/finance/summary",
            "/api/v2/finance/entries",
            f"/api/v2/finance/entries/{identifier}",
            f"/api/v2/reviews/{identifier}",
            f"/api/v2/reviews/{identifier}/history",
            "/api/v2/sessions",
            f"/api/v2/sessions/{identifier}",
            "/api/v2/system/status",
            STATUS_ROUTE,
        ]

        for route in routes:
            with self.subTest(route=route):
                response = self.client.get(route)

                self.assertEqual(
                    response.status_code,
                    401,
                )

    def test_cookie_login(self):
        response = self.login()

        self.assertTrue(response.json()["authenticated"])

        self.assertNotIn(
            "token",
            response.json(),
        )

        cookie = response.headers["set-cookie"].lower()

        self.assertIn("httponly", cookie)
        self.assertIn("samesite=strict", cookie)

        self.assertNotIn(
            self.password,
            response.text,
        )

    def test_session_restoration(self):
        self.login()

        for _ in range(3):
            response = self.client.get(
                STATUS_ROUTE,
                headers=BROWSER,
            )

            self.assertEqual(
                response.status_code,
                200,
            )

            self.assertTrue(response.json()["authenticated"])

    def test_cross_origin_rejection(self):
        self.login()

        response = self.client.post(
            "/api/lock",
            headers={
                "Origin": "https://example.invalid",
                "X-BelegFlow-Browser": "1",
            },
        )

        self.assertEqual(
            response.status_code,
            403,
        )

        self.assertTrue(server.SESSION)

    def test_missing_browser_header(self):
        self.login()

        response = self.client.post(
            "/api/lock",
            headers={"Origin": ORIGIN},
        )

        self.assertEqual(
            response.status_code,
            403,
        )

    def test_logout_invalidates_session(self):
        self.login()

        response = self.client.post(
            "/api/lock",
            headers=BROWSER,
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertFalse(server.SESSION)

        response = self.client.get(
            STATUS_ROUTE,
            headers=BROWSER,
        )

        self.assertEqual(
            response.status_code,
            401,
        )

    def test_expired_session(self):
        self.login()

        server.SESSION["expires"] = time.monotonic() - 10

        response = self.client.get(
            STATUS_ROUTE,
            headers=BROWSER,
        )

        self.assertEqual(
            response.status_code,
            401,
        )

    def test_encrypted_database_header(self):
        self.login()

        with self.db.open("rb") as handle:
            header = handle.read(16)

        self.assertNotEqual(
            header,
            b"SQLite format 3\x00",
        )

    def test_no_store_session_response(self):
        self.login()

        response = self.client.get(
            STATUS_ROUTE,
            headers=BROWSER,
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertIn(
            "no-store",
            response.headers.get("cache-control", ""),
        )


if __name__ == "__main__":
    unittest.main()
