import platform
import shutil
from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request

from .database import connection
from .local_http import request_json

OLLAMA_BASE = "http://127.0.0.1:11434"
MAX_RESPONSE = 2 * 1024 * 1024


def ollama_get(path):
    if path not in {"/api/version", "/api/tags"}:
        raise ValueError("Invalid Ollama endpoint")

    return request_json(
        path,
        timeout=4,
        max_response=MAX_RESPONSE,
    )


def ollama_status():
    result = {
        "available": False,
        "endpoint": OLLAMA_BASE,
        "version": None,
        "models": [],
    }

    try:
        version = ollama_get("/api/version")
        tags = ollama_get("/api/tags")

        models = []

        for item in tags.get("models", [])[:250]:
            if not isinstance(item, dict):
                continue

            name = item.get("name") or item.get("model")

            if not isinstance(name, str):
                continue

            size = item.get("size", 0)

            models.append(
                {
                    "name": name[:200],
                    "size_bytes": (size if isinstance(size, int) and size >= 0 else 0),
                }
            )

        result.update(
            {
                "available": True,
                "version": str(version.get("version", "unknown"))[:100],
                "models": models,
            }
        )

    except Exception:
        result["error_code"] = "OLLAMA_UNAVAILABLE"

    return result


def create_system_router(
    db_path,
    require_session,
    session_timeout,
):
    router = APIRouter(
        prefix="/api/v2/system",
        tags=["system"],
    )

    @router.get("/status")
    def system_status(request: Request):
        password = require_session(request)

        db = Path(db_path)

        if not db.is_file():
            raise HTTPException(503, "Workspace unavailable")

        try:
            with connection(db, password) as con:
                row = con.execute("PRAGMA cipher_version").fetchone()

                cipher_version = row[0] if row else None

                if not cipher_version:
                    raise RuntimeError("Encryption unavailable")

                con.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()

            storage = shutil.disk_usage(db.parent)

            database_size = sum(
                path.stat().st_size
                for path in [
                    db,
                    Path(str(db) + "-wal"),
                    Path(str(db) + "-journal"),
                ]
                if path.is_file()
            )

        except Exception:
            raise HTTPException(
                503,
                "Workspace diagnostics failed",
            ) from None

        ai = ollama_status()

        require_session(request)

        return {
            "application": "BelegFlow AI",
            "publisher": "STUDIO M360",
            "checked_at": datetime.now(UTC).isoformat(),
            "runtime": {
                "python": platform.python_version(),
                "operating_system": platform.system(),
                "architecture": platform.machine(),
            },
            "database": {
                "accessible": True,
                "cipher_version": cipher_version,
                "size_bytes": database_size,
                "disk_free_bytes": storage.free,
                "disk_total_bytes": storage.total,
            },
            "security": {
                "session_timeout_seconds": session_timeout,
                "storage_encryption": "SQLCipher",
            },
            "ollama": ai,
        }

    return router
