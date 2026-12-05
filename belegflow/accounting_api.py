from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from .accounting import (
    approve_assignment,
    assignment_history,
    initialize_accounting,
    register_account,
    suggest_accounts,
)
from .assistant_api import execute
from .database import connection


class StrictRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )


class AccountRequest(StrictRequest):
    framework: Literal["SKR03", "SKR04"]
    fiscal_year: int = Field(ge=2000, le=2100)
    account_number: str = Field(pattern=r"^[0-9]{4,8}$")
    account_name: str = Field(min_length=1, max_length=200)
    direction: Literal["income", "expense", "both"]
    source_url: str = Field(min_length=1, max_length=2000)
    rights_note: str = Field(min_length=1, max_length=2000)
    confirmed: StrictBool = False


class AssignmentRequest(StrictRequest):
    framework: Literal["SKR03", "SKR04"]
    fiscal_year: int = Field(ge=2000, le=2100)
    account_number: str = Field(pattern=r"^[0-9]{4,8}$")
    review_note: str = Field(min_length=1, max_length=2000)
    confirmed: StrictBool = False


def create_accounting_router(db_path, require_session):
    router = APIRouter(prefix="/api/v2/accounting")

    @router.post("/accounts", status_code=201)
    def register(payload: AccountRequest, request: Request):
        return execute(
            request,
            require_session,
            lambda p: register_account(
                db_path,
                p,
                payload.framework,
                payload.fiscal_year,
                payload.account_number,
                payload.account_name,
                payload.direction,
                payload.source_url,
                payload.rights_note,
                confirmed=payload.confirmed,
            ),
        )

    @router.get("/accounts")
    def accounts(
        request: Request,
        framework: Literal["SKR03", "SKR04"],
        fiscal_year: int,
    ):
        def operation(p):
            if not 2000 <= fiscal_year <= 2100:
                raise ValueError("Invalid fiscal year")

            initialize_accounting(db_path, p)

            with connection(db_path, p) as con:
                rows = con.execute(
                    """
                    SELECT account_number,
                           account_name,
                           direction,
                           source_url,
                           rights_note
                    FROM accounting_accounts
                    WHERE framework = ?
                      AND fiscal_year = ?
                    ORDER BY account_number
                    """,
                    (framework, fiscal_year),
                ).fetchall()

            return {
                "framework": framework,
                "fiscal_year": fiscal_year,
                "accounts": [
                    {
                        "account_number": row[0],
                        "account_name": row[1],
                        "direction": row[2],
                        "source_url": row[3],
                        "rights_note": row[4],
                    }
                    for row in rows
                ],
            }

        return execute(request, require_session, operation)

    @router.get("/entries/{entry_id}/suggestions")
    def suggestions(
        entry_id: UUID,
        request: Request,
        framework: Literal["SKR03", "SKR04"],
        fiscal_year: int,
    ):
        return execute(
            request,
            require_session,
            lambda p: {
                "suggestions": suggest_accounts(
                    db_path,
                    p,
                    str(entry_id),
                    framework,
                    fiscal_year,
                )
            },
        )

    @router.post("/entries/{entry_id}/assign")
    def assign(
        entry_id: UUID,
        payload: AssignmentRequest,
        request: Request,
    ):
        return execute(
            request,
            require_session,
            lambda p: approve_assignment(
                db_path,
                p,
                str(entry_id),
                payload.framework,
                payload.fiscal_year,
                payload.account_number,
                payload.review_note,
                confirmed=payload.confirmed,
            ),
        )

    @router.get("/entries/{entry_id}/history")
    def history(entry_id: UUID, request: Request):
        return execute(
            request,
            require_session,
            lambda p: {"history": assignment_history(db_path, p, str(entry_id))},
        )

    return router
