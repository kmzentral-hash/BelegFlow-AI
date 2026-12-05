from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import APIRouter, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from .assistant_api import execute


class ExportRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )

    date_from: str = Field(min_length=10, max_length=10)
    date_to: str = Field(min_length=10, max_length=10)
    confirmed: StrictBool = False


def download_response(data, filename, media_type):
    return Response(
        content=data,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
            "Pragma": "no-cache",
            "X-Content-Type-Options": "nosniff",
        },
    )


def create_export_router(db_path, require_session):
    router = APIRouter(prefix="/api/v2/export")

    @router.post("/package")
    def package(payload: ExportRequest, request: Request):
        def operation(p):
            if payload.confirmed is not True:
                raise ValueError("Confirmation required")

            from .export_engine import (
                create_export,
                verify_export,
            )

            with TemporaryDirectory(prefix="belegflow_export_") as tmp:
                result = create_export(
                    db_path,
                    p,
                    payload.date_from,
                    payload.date_to,
                    tmp,
                    confirmed=True,
                )

                path = Path(result["path"]).resolve()

                if path.parent != Path(tmp).resolve():
                    raise RuntimeError("Invalid export location")

                verify_export(path)

                data = path.read_bytes()
                filename = path.name

            return download_response(
                data,
                filename,
                "application/zip",
            )

        return execute(request, require_session, operation)

    return router
