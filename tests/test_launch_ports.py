"""Synthetic loopback integration checks; the real workspace is never opened."""

from contextlib import contextmanager
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
import time
import unittest

from belegflow.launch_runtime import instance_file, running_port

ROOT = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"
DEFAULT = 8765
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class ForeignHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        # Intentional lookalike without the active workspace's proof.
        body = b'{"status":"ok","application":"BelegFlow AI","marker":"synthetic foreign service"}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, _format, *args):
        pass


@contextmanager
def foreign_listener(port):
    with ThreadingHTTPServer((HOST, port), ForeignHandler) as server:
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join(timeout=3)


def request(port, route, *, method="GET", headers=None, data=None):
    connection = http.client.HTTPConnection(HOST, port, timeout=1.5)
    try:
        connection.request(method, route, body=data, headers=headers or {})
        response = connection.getresponse()
        return response.status, {key.lower(): value for key, value in response.getheaders()}, response.read()
    finally:
        connection.close()


@contextmanager
def run_launcher(arguments, environment, database):
    process = subprocess.Popen(
        arguments, cwd=ROOT, env=environment, creationflags=NO_WINDOW,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        encoding="utf-8", errors="replace",
    )
    try:
        yield process
    finally:
        if process.poll() is None:
            # The batch may have launched the real Python behind a venv
            # redirector. End only the server proven to own this test DB.
            try:
                record = json.loads(instance_file(database).read_text(encoding="utf-8"))
                pid = record.get("pid")
                if (
                    type(pid) is int and pid > 0 and pid != os.getpid()
                    and running_port(database) == record["port"]
                ):
                    os.kill(pid, signal.SIGTERM)
                    process.wait(timeout=4)
            except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
                pass
        if process.poll() is None:
            if os.name == "nt":
                # Only this test's known launcher and its children.
                subprocess.run(
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    capture_output=True, timeout=5, creationflags=NO_WINDOW,
                )
            if process.poll() is None:
                process.kill()
        process.communicate(timeout=6)


def wait_until_ready(record, process, foreign_port):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if process.poll() is not None:
            out, err = process.communicate(timeout=4)
            raise AssertionError(f"Launcher exited with {process.returncode}:\n{out}\n{err}")
        try:
            port = json.loads(record.read_text(encoding="utf-8"))["port"]
            if port != foreign_port:
                status, _, body = request(port, "/api/health")
                if status == 200 and json.loads(body)["application"] == "BelegFlow AI":
                    return port
        except (OSError, http.client.HTTPException, ValueError, KeyError):
            pass
        time.sleep(0.10)
    raise AssertionError("BelegFlow did not answer on a distinct local port.")


class LauncherPortTests(unittest.TestCase):
    def check_collision(self, occupied, arguments):
        with TemporaryDirectory(prefix="belegflow-port-test-") as directory:
            app_data = Path(directory)
            workspace = app_data / "BelegFlowAI-Development"
            workspace.mkdir()
            environment = {**os.environ, "LOCALAPPDATA": str(app_data), "PYTHONDONTWRITEBYTECODE": "1"}
            database = workspace / "belegflow.db"
            record = instance_file(database)
            record.write_text(json.dumps({"port": occupied, "token": secrets.token_hex(32)}), encoding="utf-8")

            with run_launcher(arguments, environment, database) as process:
                actual = wait_until_ready(record, process, occupied)
                origin = f"http://{HOST}:{actual}"
                status, _, body = request(actual, "/ui/")
                self.assertEqual(status, 200, body)
                self.assertIn(b"BelegFlow", body)

                # The actual port is authoritative for both host validation and CSRF.
                invalid_host = request(actual, "/api/health", headers={"Host": f"{HOST}:{occupied}"})
                self.assertEqual(invalid_host[0], 403)
                invalid_origin = request(actual, "/api/health", headers={"Origin": f"http://{HOST}:{occupied}"})
                self.assertEqual(invalid_origin[0], 403)
                browser = {"X-BelegFlow-Browser": "1", "Origin": origin}
                password = secrets.token_hex(32)
                status, headers, body = request(
                    actual, "/api/setup/create", method="POST",
                    headers={**browser, "Content-Type": "application/json"},
                    data=json.dumps({"password": password, "password_confirm": password}).encode("utf-8"),
                )
                self.assertEqual(status, 201, body)
                self.assertIn("httponly", headers["set-cookie"].lower())
                self.assertIn("samesite=strict", headers["set-cookie"].lower())
                self.assertEqual(headers["cache-control"], "no-store")
                cookie = headers["set-cookie"].split(";", 1)[0]
                status, _, body = request(
                    actual, "/api/v2/session/status", headers={**browser, "Cookie": cookie},
                )
                self.assertEqual(status, 200, body)
                self.assertTrue(json.loads(body)["authenticated"])
                status, _, body = request(
                    actual, "/api/lock", method="POST",
                    headers={"X-BelegFlow-Browser": "1", "Cookie": cookie},
                )
                self.assertEqual(status, 403, body)

                second = subprocess.run(
                    arguments, cwd=ROOT, env=environment, creationflags=NO_WINDOW,
                    capture_output=True, encoding="utf-8", errors="replace", timeout=15,
                )
                self.assertEqual(second.returncode, 0, (second.stdout, second.stderr))
                self.assertIn("laeuft bereits", second.stdout)
                self.assertIn(origin + "/ui/", second.stdout)
                self.assertIsNone(process.poll())
                self.assertIn(b"synthetic foreign service", request(occupied, "/api/health")[2])

    def test_explicit_preferred_port_fallback_and_session_security(self):
        with foreign_listener(0) as occupied:
            self.check_collision(occupied, [sys.executable, "-B", "-m", "belegflow.server_entry", "--port", str(occupied)])

    @unittest.skipUnless(os.name == "nt", "Windows batch launcher")
    def test_real_batch_on_occupied_default_port_without_browser(self):
        # Do not stop or inspect an unrelated program that happens to hold 8765.
        try:
            fixture = foreign_listener(DEFAULT)
            occupied = fixture.__enter__()
        except OSError:
            self.skipTest("Default port already in use before the synthetic fixture.")
        try:
            interpreter = ROOT / ".venv" / "Scripts" / "python.exe"
            if not interpreter.is_file():
                self.skipTest("Project Python environment not installed; never install in this test.")
            check = subprocess.run(
                [str(interpreter), "-B", "-m", "pip", "check"], cwd=ROOT,
                capture_output=True, timeout=8, creationflags=NO_WINDOW,
            )
            if check.returncode:
                self.skipTest("Existing dependencies not consistent; never repair in this test.")
            self.check_collision(occupied, ["cmd.exe", "/d", "/c", "start.bat", "--no-browser"])
        finally:
            fixture.__exit__(None, None, None)


if __name__ == "__main__":
    unittest.main()
