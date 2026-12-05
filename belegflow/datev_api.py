from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from .assistant_api import execute
from .datev_prepare import (
    collect_preparations,
    export_preparations,
    prepare_posting,
)
from .export_api import download_response


class StrictRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )


class PostingRequest(StrictRequest):
    counter_account: str = Field(pattern=r"^[0-9]{4,8}$")
    debit_credit: Literal["S", "H"]
    tax_key: str = Field(default="", pattern=r"^[0-9]{0,4}$")
    posting_text: str = Field(min_length=1, max_length=60)
    review_note: str = Field(min_length=1, max_length=2000)
    confirmed: StrictBool = False


class DatevExportRequest(StrictRequest):
    framework: Literal["SKR03", "SKR04"]
    fiscal_year: int = Field(ge=2000, le=2100)
    date_from: str = Field(min_length=10, max_length=10)
    date_to: str = Field(min_length=10, max_length=10)
    confirmed: StrictBool = False


def create_datev_router(db_path, require_session):
    router = APIRouter(prefix="/api/v2/datev")

    @router.post("/entries/{entry_id}/prepare")
    def prepare(
        entry_id: UUID,
        payload: PostingRequest,
        request: Request,
    ):
        return execute(
            request,
            require_session,
            lambda p: prepare_posting(
                db_path,
                p,
                str(entry_id),
                payload.counter_account,
                payload.debit_credit,
                payload.tax_key,
                payload.posting_text,
                payload.review_note,
                confirmed=payload.confirmed,
            ),
        )

    @router.get("/preview")
    def preview(
        request: Request,
        framework: Literal["SKR03", "SKR04"],
        fiscal_year: int,
        date_from: str,
        date_to: str,
    ):
        return execute(
            request,
            require_session,
            lambda p: collect_preparations(
                db_path,
                p,
                framework,
                fiscal_year,
                date_from,
                date_to,
            ),
        )

    @router.post("/export")
    def export(
        payload: DatevExportRequest,
        request: Request,
    ):
        def operation(p):
            if payload.confirmed is not True:
                raise ValueError("Confirmation required")

            with TemporaryDirectory(prefix="belegflow_datev_") as tmp:
                result = export_preparations(
                    db_path,
                    p,
                    payload.framework,
                    payload.fiscal_year,
                    payload.date_from,
                    payload.date_to,
                    tmp,
                    confirmed=True,
                )

                path = Path(result["path"]).resolve()

                if path.parent != Path(tmp).resolve():
                    raise RuntimeError("Invalid export location")

                data = path.read_bytes()
                filename = path.name

            return download_response(
                data,
                filename,
                "text/csv",
            )

        return execute(request, require_session, operation)

    return router
