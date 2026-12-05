import unittest
from unittest.mock import MagicMock, patch

from belegflow.local_http import (
    LocalHTTPError,
    request_json,
)


class LocalHTTPTests(unittest.TestCase):
    def test_external_endpoint_rejected(self):
        for endpoint in (
            "https://example.invalid",
            "//example.invalid",
            "file:///example",
            "/api/unknown",
            "/api/tags?unexpected=1",
        ):
            with (
                self.subTest(endpoint=endpoint),
                self.assertRaises(ValueError),
            ):
                request_json(endpoint)

    @patch("belegflow.local_http.HTTPConnection")
    def test_loopback_destination(self, constructor):
        connection = constructor.return_value

        response = MagicMock()
        response.status = 200
        response.read.return_value = b'{"ok": true}'

        connection.getresponse.return_value.__enter__.return_value = response

        self.assertEqual(
            request_json("/api/tags"),
            {"ok": True},
        )

        constructor.assert_called_once_with(
            "127.0.0.1",
            11434,
            timeout=180,
        )

        connection.close.assert_called_once()

    @patch("belegflow.local_http.HTTPConnection")
    def test_redirect_rejected(self, constructor):
        connection = constructor.return_value

        response = MagicMock()
        response.status = 302

        connection.getresponse.return_value.__enter__.return_value = response

        with self.assertRaises(LocalHTTPError):
            request_json("/api/tags")

        response.read.assert_not_called()
        connection.close.assert_called_once()

    @patch("belegflow.local_http.HTTPConnection")
    def test_response_limit(self, constructor):
        connection = constructor.return_value

        response = MagicMock()
        response.status = 200
        response.read.return_value = b"x" * 11

        connection.getresponse.return_value.__enter__.return_value = response

        with self.assertRaises(LocalHTTPError):
            request_json(
                "/api/tags",
                max_response=10,
            )

        response.read.assert_called_once_with(11)
        connection.close.assert_called_once()

    @patch("belegflow.local_http.HTTPConnection")
    def test_invalid_json_rejected(self, constructor):
        connection = constructor.return_value

        response = MagicMock()
        response.status = 200
        response.read.return_value = b"invalid json"

        connection.getresponse.return_value.__enter__.return_value = response

        with self.assertRaises(LocalHTTPError):
            request_json("/api/tags")

        connection.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
