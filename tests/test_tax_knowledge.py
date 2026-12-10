import secrets
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient

from belegflow.assistant import ask
from belegflow.browser_session import BrowserSessionMiddleware
from belegflow.database import initialize
from belegflow.ollama_client import OllamaError
from belegflow.operation_lock import AI_LOCK
from belegflow.orchestrator import Intent, orchestrate
from belegflow.tax_knowledge import search_knowledge
from belegflow.tax_knowledge_api import MAX_REQUEST_BYTES, create_tax_knowledge_router

URL = "/api/v2/knowledge-sources"
ORIGIN = "http://127.0.0.1:8765"
HEADERS = {"Origin": ORIGIN, "X-BelegFlow-Browser": "1"}
FIXTURE = {
    "title": "Synthetic document inventory",
    "source_url": "https://www.gesetze-im-internet.de/synthetic-test-only",
    "category": "Synthetic reference",
    "reference_date": "2026-01-01",
    "rights_note": "Synthetic text generated for local tests; no third-party text.",
    "content": "The fictitious reference is BF-FIXTURE-171. <script>Fixture only</script>",
}


class TaxKnowledgeTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "synthetic.db"
        self.password = secrets.token_hex(32)
        self.token = secrets.token_urlsafe(32)
        initialize(self.db, self.password)

        def require_session(request: Request):
            if request.headers.get("authorization") != "Bearer " + self.token:
                raise HTTPException(401, "Session required")
            return self.password

        app = FastAPI()
        app.add_middleware(BrowserSessionMiddleware)
        app.include_router(create_tax_knowledge_router(self.db, require_session))
        self.client = TestClient(app, base_url=ORIGIN)
        self.addCleanup(self.client.close)

    def authenticate(self):
        self.client.cookies.set("belegflow_session", self.token)

    def import_fixture(self):
        response = self.client.post(URL, headers=HEADERS, json=FIXTURE)
        self.assertEqual(response.status_code, 201)
        return response.json()["id"]

    def detail(self, source_id):
        response = self.client.get(f"{URL}/{source_id}", headers=HEADERS)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("cache-control"), "no-store")
        return response.json()

    def test_auth_csrf_payload_limits_and_no_validation_echo(self):
        self.assertEqual(self.client.get(URL).status_code, 401)
        self.assertEqual(self.client.post(URL, headers=HEADERS, json=FIXTURE).status_code, 401)
        self.authenticate()
        cross_site = {**HEADERS, "Origin": "https://example.invalid"}
        self.assertEqual(self.client.post(URL, headers=cross_site, json=FIXTURE).status_code, 403)
        self.assertEqual(self.client.post(URL, headers=HEADERS, content="data").status_code, 415)
        large = self.client.post(
            URL,
            headers={**HEADERS, "Content-Type": "application/json"},
            content=b"x" * (MAX_REQUEST_BYTES + 1),
        )
        self.assertEqual(large.status_code, 413)
        invalid = self.client.post(
            URL, headers=HEADERS, json={**FIXTURE, "content": "PRIVATE-SYNTHETIC-" * 3000}
        )
        self.assertEqual(invalid.status_code, 422)
        self.assertNotIn("PRIVATE-SYNTHETIC", invalid.text)
        self.assertEqual(self.client.get(URL, headers=HEADERS).json()["sources"], [])

    def test_explicit_versioned_review_and_source_retrieval(self):
        self.authenticate()
        with patch("belegflow.tax_knowledge.embed", return_value=[1.0, 0.0]) as embedding:
            source_id = self.import_fixture()
            self.assertEqual(embedding.call_count, 0)
            self.assertEqual(search_knowledge(self.db, self.password, "invoice fixture"), [])
            record = self.detail(source_id)
            self.assertEqual(record["content"], FIXTURE["content"])
            self.assertFalse(record["reviewed"])

            listing = self.client.get(URL, headers=HEADERS).json()["sources"]
            self.assertEqual(len(listing), 1)
            self.assertNotIn("content", listing[0])
            self.assertNotIn("vector_json", listing[0])

            route = f"{URL}/{source_id}/review"
            body = {"content_hash": record["content_hash"], "confirmed": True}
            response = self.client.post(route, headers=HEADERS, json={**body, "confirmed": False})
            self.assertEqual(response.status_code, 422)
            response = self.client.post(route, headers=HEADERS, json={**body, "content_hash": "0" * 64})
            self.assertEqual(response.status_code, 422)
            self.assertEqual(embedding.call_count, 0)
            response = self.client.post(route, headers=HEADERS, json=body)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json()["reviewed"])
            self.assertEqual(embedding.call_count, 1)
            repeated = self.client.post(route, headers=HEADERS, json=body)
            self.assertTrue(repeated.json()["already_reviewed"])
            self.assertEqual(embedding.call_count, 1)
            hits = search_knowledge(self.db, self.password, "invoice fixture")
            self.assertEqual(hits[0]["source_id"], source_id)
            self.assertFalse(hits[0]["current_validity_verified"])
            duplicate = self.client.post(URL, headers=HEADERS, json=FIXTURE)
            self.assertTrue(duplicate.json()["duplicate"])
            self.assertTrue(duplicate.json()["reviewed"])

            with patch("belegflow.assistant.ask_model") as model:
                expert = ask(self.db, self.password, "invoice fixture", "expert")
                self.assertIn("BF-FIXTURE-171", expert["answer"])
                self.assertIn("2026-01-01", expert["answer"])
                self.assertEqual(expert["sources"][0]["source_id"], "K1")
                self.assertIsNone(expert["model"])
                model.assert_not_called()

    def test_index_failure_retains_pending_review(self):
        self.authenticate()
        source_id = self.import_fixture()
        record = self.detail(source_id)
        with patch("belegflow.tax_knowledge.embed", side_effect=OllamaError("test")):
            response = self.client.post(
                f"{URL}/{source_id}/review",
                headers=HEADERS,
                json={"content_hash": record["content_hash"], "confirmed": True},
            )
            self.assertEqual(response.status_code, 503)
        self.assertFalse(self.detail(source_id)["reviewed"])

    def test_no_reviewed_sources_never_generate_expert_answer(self):
        self.authenticate()
        self.import_fixture()
        with (
            patch("belegflow.assistant.ask_model") as legacy_model,
            patch("belegflow.orchestrator.ask_model") as model,
            patch("belegflow.orchestrator.classify_intent", return_value=Intent(
                mode="expert", search_query="fixture", clarification=""
            )),
        ):
            answer = ask(self.db, self.password, "fixture", "expert")
            modern = orchestrate(self.db, self.password, "fixture")
        for result in (answer, modern):
            self.assertEqual(result["sources"], [])
            self.assertIn("Keine passende", result["answer"])
            self.assertNotIn("BF-FIXTURE-171", result["answer"])
        legacy_model.assert_not_called()
        model.assert_not_called()

    def test_write_rate_limit(self):
        self.authenticate()
        for _ in range(8):
            self.import_fixture()
        blocked = self.client.post(URL, headers=HEADERS, json=FIXTURE)
        self.assertEqual(blocked.status_code, 429)


    def test_metadata_stays_available_while_ai_busy(self):
        self.authenticate()
        self.assertTrue(AI_LOCK.acquire(blocking=False))
        try:
            source_id = self.import_fixture()
            record = self.detail(source_id)
            response = self.client.post(
                f"{URL}/{source_id}/review",
                headers=HEADERS,
                json={"content_hash": record["content_hash"], "confirmed": True},
            )
            self.assertEqual(response.status_code, 409)
            self.assertFalse(self.detail(source_id)["reviewed"])
        finally:
            AI_LOCK.release()
