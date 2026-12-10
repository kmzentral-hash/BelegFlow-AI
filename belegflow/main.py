import hashlib
import os
import secrets
import time
import uuid
from pathlib import Path
from pathlib import Path as FrontendPath
from threading import RLock
from typing import TypedDict
from urllib.parse import quote
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from defusedxml.common import DefusedXmlException

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import __version__
from .accounting_api import create_accounting_router
from .assistant_api import create_router
from .browser_session import (
    BrowserSessionMiddleware,
    browser_login_response,
)
from .database import connection, initialize
from .datev_api import create_datev_router
from .document_parser import (
    SUPPORTED_EXTENSIONS,
    parse_xml,
    validate_office_archive,
)
from .export_api import create_export_router
from .finance_api import create_finance_router
from .launch_runtime import (
    CHALLENGE_HEADER,
    DEFAULT_PORT,
    allowed_local_hosts,
    instance_proof,
    publish_instance,
)
from .system_api import create_system_router
from .tax_knowledge_api import create_tax_knowledge_router
from .unified_api import create_unified_router
from .vault import MAX_FILE_SIZE, list_documents, read_document

from contextlib import asynccontextmanager

from .workspace_lock import workspace_lock


@asynccontextmanager
async def application_lifespan(application):
    port = getattr(application.state, "local_port", DEFAULT_PORT)
    token = getattr(application.state, "launch_token", None)
    with workspace_lock(DB_PATH), publish_instance(DB_PATH, port, token):
        application.state.workspace_ready = True
        try:
            yield
        finally:
            application.state.workspace_ready = False
            clear_session()


app = FastAPI(
    lifespan=application_lifespan,
    title="BelegFlow AI",
    version=__version__,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


DATA_DIR = (
    Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "BelegFlowAI-Development"
)


DB_PATH = DATA_DIR / "belegflow.db"


LOCK = RLock()


class SessionState(TypedDict, total=False):
    token: str
    password: str
    expires: float


SESSION: SessionState = {}


def clear_session() -> None:
    SESSION.pop("token", None)
    SESSION.pop("password", None)
    SESSION.pop("expires", None)


SESSION_TIMEOUT = 900


LAST_ATTEMPT = 0.0


class UnlockRequest(BaseModel):
    password: str = Field(min_length=12, max_length=256)


@app.middleware("http")
async def local_security(request: Request, call_next):

    if not getattr(request.app.state, "workspace_ready", False):
        return JSONResponse(
            {"detail": "Workspace unavailable"},
            status_code=503,
        )

    port = getattr(request.app.state, "local_port", DEFAULT_PORT)
    hosts = allowed_local_hosts(port)
    if request.headers.get("host") not in hosts:
        return JSONResponse({"detail": "Invalid host"}, status_code=403)

    origin = request.headers.get("origin")
    if origin and origin not in {f"http://{host}" for host in hosts}:
        return JSONResponse({"detail": "Invalid origin"}, status_code=403)

    response = await call_next(request)

    response.headers["Cache-Control"] = "no-store"

    response.headers["X-Content-Type-Options"] = "nosniff"

    response.headers["X-Frame-Options"] = "DENY"

    return response


def require_session(request):

    token = request.headers.get("Authorization", "")

    with LOCK:
        expected = SESSION.get("token")

        if not expected or not secrets.compare_digest(
            token.encode("utf-8"),
            ("Bearer " + expected).encode("utf-8"),
        ):
            raise HTTPException(401, "Database locked")

        if time.monotonic() > SESSION["expires"]:
            clear_session()

            raise HTTPException(401, "Session expired")

        SESSION["expires"] = time.monotonic() + SESSION_TIMEOUT

        return SESSION["password"]


@app.get("/api/health")
def health(request: Request):
    result = {
        "status": "ok",
        "application": "BelegFlow AI",
        "mode": "local-development",
        "version": __version__,
    }
    token = getattr(request.app.state, "launch_token", None)
    if token is not None:
        proof = instance_proof(token, request.headers.get(CHALLENGE_HEADER))
        if proof is not None:
            result["instance_proof"] = proof
    return result


def unlock(payload: UnlockRequest):

    global LAST_ATTEMPT

    with LOCK:
        now = time.monotonic()

        if now - LAST_ATTEMPT < 3:
            raise HTTPException(429, "Retry later")

        LAST_ATTEMPT = now

        try:
            initialize(DB_PATH, payload.password)

        except Exception:
            raise HTTPException(401, "Unable to unlock database") from None

        token = secrets.token_urlsafe(32)

        clear_session()

        SESSION.update(
            {
                "token": token,
                "password": payload.password,
                "expires": time.monotonic() + SESSION_TIMEOUT,
            }
        )

        return {"token": token, "expires_in": SESSION_TIMEOUT}


@app.post("/api/lock")
def lock(request: Request):

    with LOCK:
        require_session(request)

        clear_session()

    return {"status": "locked"}


def validate_format(filename, data):

    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        return False

    signatures = {
        ".pdf": b"%PDF-",
        ".png": b"\x89PNG\r\n\x1a\n",
        ".jpg": b"\xff\xd8\xff",
        ".jpeg": b"\xff\xd8\xff",
    }

    if ext in signatures:
        return data.startswith(signatures[ext])

    if ext in {".tif", ".tiff"}:
        return bytes(data[:4]) in {
            b"II*\x00",
            b"MM\x00*",
            b"II+\x00",
            b"MM\x00+",
        }

    if ext == ".webp":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"

    if ext in {".docx", ".xlsx"}:
        required_entries = {
            ".docx": {"[Content_Types].xml", "word/document.xml"},
            ".xlsx": {"[Content_Types].xml", "xl/workbook.xml"},
        }[ext]
        try:
            names = validate_office_archive(data)
        except (BadZipFile, OSError, ValueError):
            return False
        return required_entries.issubset(names)

    if ext == ".xml":
        try:
            parse_xml(data)
            return True
        except (DefusedXmlException, ParseError, ValueError):
            return False

    if ext in {".txt", ".csv"}:
        try:
            data.decode("utf-8")

            return b"\x00" not in data

        except UnicodeDecodeError:
            return False

    return False


@app.post("/api/documents")
async def upload(request: Request):

    with LOCK:
        require_session(request)

    filename = request.headers.get("X-Filename", "")

    if (
        not filename
        or len(filename) > 200
        or any(c in filename for c in "/\\:")
        or any(ord(c) < 32 for c in filename)
        or filename in {".", ".."}
    ):
        raise HTTPException(400, "Invalid filename")

    if request.headers.get("content-type") != "application/octet-stream":
        raise HTTPException(415, "Binary upload required")

    data = bytearray()

    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_FILE_SIZE:
            raise HTTPException(413, "File too large")

        data.extend(chunk)

    if not data or not validate_format(filename, data):
        raise HTTPException(415, "Unsupported document format")

    digest = hashlib.sha256(data).hexdigest()

    with LOCK:
        password = require_session(request)

        with connection(DB_PATH, password) as con:
            con.execute("BEGIN IMMEDIATE")

            existing = con.execute(
                "SELECT id FROM documents WHERE sha256 = ?",
                (digest,),
            ).fetchone()

            if existing:
                return {"id": existing[0], "duplicate": True}

            document_id = str(uuid.uuid4())

            con.execute(
                """INSERT INTO documents


                (id, filename, sha256, size_bytes, content)


                VALUES (?, ?, ?, ?, ?)""",
                (document_id, filename, digest, len(data), bytes(data)),
            )

            con.execute(
                "INSERT INTO audit_log (action, document_id) VALUES (?, ?)",
                ("IMPORT", document_id),
            )

    return {"id": document_id, "duplicate": False}


@app.get("/api/documents")
def documents(request: Request, q: str = ""):

    with LOCK:
        password = require_session(request)

        records = list_documents(DB_PATH, password)

    if q:
        records = [row for row in records if q.casefold() in row["filename"].casefold()]

    return {"documents": records}


@app.get("/api/documents/{document_id}")
def download(document_id: str, request: Request):

    with LOCK:
        password = require_session(request)

        try:
            data = read_document(DB_PATH, password, document_id)

        except KeyError:
            raise HTTPException(404, "Document not found") from None

        with connection(DB_PATH, password) as con:
            filename = con.execute(
                "SELECT filename FROM documents WHERE id = ?",
                (document_id,),
            ).fetchone()[0]

    return Response(
        content=data,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": "attachment; filename*=UTF-8''"
            + quote(filename, safe="")
        },
    )


app.include_router(create_router(DB_PATH, require_session))
app.include_router(create_tax_knowledge_router(DB_PATH, require_session))


app.include_router(create_unified_router(DB_PATH, require_session))


app.include_router(create_finance_router(DB_PATH, require_session))


app.include_router(create_accounting_router(DB_PATH, require_session))


app.include_router(create_export_router(DB_PATH, require_session))


app.include_router(create_datev_router(DB_PATH, require_session))


# BELEGFLOW_FRONTEND_MOUNT


app.mount(
    "/ui",
    StaticFiles(
        directory=str(FrontendPath(__file__).resolve().parent / "frontend"),
        html=True,
    ),
    name="belegflow_frontend",
)


# FIRST_RUN_SETUP_V2


class SetupPasswordRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )

    password: str = Field(min_length=12, max_length=256)
    password_confirm: str = Field(min_length=12, max_length=256)


@app.get("/api/setup/status")
def workspace_setup_status():
    with LOCK:
        return {
            "initialized": DB_PATH.exists(),
            "password_min_length": 12,
            "session_timeout": SESSION_TIMEOUT,
        }


@app.post("/api/setup/create", status_code=201)
def workspace_setup_create(payload: SetupPasswordRequest, request: Request):
    with LOCK:
        if DB_PATH.exists():
            raise HTTPException(409, "Database already exists")

        if any(
            Path(str(DB_PATH) + suffix).exists()
            for suffix in ("-wal", "-shm", "-journal")
        ):
            raise HTTPException(409, "Database recovery required")

        if payload.password != payload.password_confirm:
            raise HTTPException(422, "Passwords do not match")

        if not payload.password.strip():
            raise HTTPException(422, "Invalid password")

        return browser_login_response(
            request, unlock(UnlockRequest(password=payload.password)), 201
        )


@app.post("/api/unlock")
def workspace_unlock_existing(payload: UnlockRequest, request: Request):
    with LOCK:
        if not DB_PATH.exists():
            raise HTTPException(409, "Setup required")

        return browser_login_response(request, unlock(payload), 200)


# M6.9A SYSTEM CENTER


app.include_router(
    create_system_router(
        DB_PATH,
        require_session,
        SESSION_TIMEOUT,
    )
)


# M6.9D BROWSER SESSION MANAGEMENT


app.add_middleware(BrowserSessionMiddleware)


@app.get("/api/v2/session/status")
def browser_session_status(request: Request):
    require_session(request)

    return {
        "authenticated": True,
        "expires_in": SESSION_TIMEOUT,
    }


from fastapi.exceptions import RequestValidationError


@app.exception_handler(RequestValidationError)
async def safe_validation_error(request, exc):
    return JSONResponse(
        {"detail": "Invalid request data"},
        status_code=422,
        headers={"Cache-Control": "no-store"},
    )
