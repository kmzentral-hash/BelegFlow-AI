"""Bind loopback and verify a single instance recorded for this workspace."""

from contextlib import contextmanager
import hashlib
import hmac
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import re
import secrets
import socket
from tempfile import NamedTemporaryFile

LOCAL_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
CHALLENGE_HEADER = "X-BelegFlow-Launch-Challenge"
_NONCE = re.compile(r"[a-f0-9]{64}")


def allowed_local_hosts(port):
    return {f"{LOCAL_HOST}:{port}", f"localhost:{port}"}


def instance_proof(token, challenge):
    if not isinstance(challenge, str) or not _NONCE.fullmatch(challenge):
        return None
    return hmac.new(bytes.fromhex(token), challenge.encode("ascii"), hashlib.sha256).hexdigest()


def instance_file(db_path: Path) -> Path:
    return db_path.with_suffix(".launch.json")


@contextmanager
def publish_instance(db_path, port, token):
    """Expose the current port only while the caller owns the workspace lock."""
    if token is None:
        yield
        return
    target = instance_file(db_path)
    temporary = None
    try:
        # Private on POSIX; on Windows inherit the user's LocalAppData permissions.
        # This record contains neither a DB password nor any document data.
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=target.parent, prefix=".belegflow-launch-",
            delete=False,
        ) as file:
            temporary = Path(file.name)
            json.dump({"port": port, "token": token, "pid": os.getpid()}, file)
        os.replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    try:
        yield
    finally:
        try:
            target.unlink(missing_ok=True)
        except OSError:
            # A stale record cannot authenticate a different service.
            pass


def running_port(db_path):
    """Prove the app identity at the single prior port, with no redirects or scan."""
    connection = None
    try:
        with instance_file(db_path).open("rb") as file:
            payload = file.read(513)
        if len(payload) > 512:
            return None
        record = json.loads(payload)
        if not isinstance(record, dict):
            return None
        port, token = record.get("port"), record.get("token")
        if type(port) is not int or not 1024 <= port <= 65535:
            return None
        if not isinstance(token, str) or not _NONCE.fullmatch(token):
            return None
        challenge = secrets.token_hex(32)
        connection = HTTPConnection(LOCAL_HOST, port, timeout=0.35)
        connection.request("GET", "/api/health", headers={CHALLENGE_HEADER: challenge})
        with connection.getresponse() as response:
            if response.status != 200:
                return None
            raw = response.read(2049)
        if len(raw) > 2048:
            return None
        result = json.loads(raw)
        if not isinstance(result, dict):
            return None
        proof = result.get("instance_proof")
        expected = instance_proof(token, challenge)
        if (
            result.get("status") == "ok" and result.get("application") == "BelegFlow AI"
            and isinstance(proof, str) and _NONCE.fullmatch(proof)
            and expected is not None and hmac.compare_digest(proof, expected)
        ):
            return port
    except (OSError, HTTPException, ValueError, RecursionError):
        return None
    finally:
        if connection is not None:
            connection.close()
    return None


def _bind(port):
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if os.name == "nt":
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        listener.bind((LOCAL_HOST, port))
        return listener
    except BaseException:
        listener.close()
        raise


def bind_listener(preferred):
    try:
        return _bind(preferred)
    except OSError:
        # Kernel selection is atomic and never tries to stop or probe a foreign service.
        return _bind(0)
