from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from .assistant_api import execute
from .finance_analytics import finance_analytics
from .finance_ledger import (
    cancel_entry,
    create_entry,
    get_entry,
    list_entries,
    record_payment,
)
from .invoice_review import (
    approve_invoice,
    get_review,
    review_history,
    revoke_review,
)


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class ConfirmationRequest(StrictRequest):
    confirmed: StrictBool = False


class ReviewRequest(ConfirmationRequest):
    corrected_data: dict = Field(default_factory=dict, max_length=30)
    review_note: str = Field(min_length=1, max_length=2000)


class EntryRequest(ConfirmationRequest):
    document_id: str = Field(min_length=36, max_length=36)
    direction: Literal["income", "expense"]
    booking_date: str = Field(min_length=10, max_length=10)
    category: str = Field(default="Sonstiges", min_length=1, max_length=120)
    note: str = Field(default="", max_length=2000)


class PaymentRequest(ConfirmationRequest):
    amount: str = Field(pattern=r"^\d{1,12}\.\d{2}$")
    payment_date: str = Field(min_length=10, max_length=10)
    reference: str = Field(min_length=1, max_length=200)


class CancelRequest(ConfirmationRequest):
    reason: str = Field(min_length=1, max_length=2000)


def register_review_routes(router, db_path, require_session):
    @router.post("/reviews/{document_id}/approve")
    def approve(
        document_id: UUID,
        payload: ReviewRequest,
        request: Request,
    ):
        return execute(
            request,
            require_session,
            lambda p: approve_invoice(
                db_path,
                p,
                str(document_id),
                payload.corrected_data,
                payload.review_note,
                confirmed=payload.confirmed,
            ),
        )

    @router.post("/reviews/{document_id}/revoke")
    def revoke(
        document_id: UUID,
        payload: ConfirmationRequest,
        request: Request,
    ):
        def operation(p):
            if payload.confirmed is not True:
                raise ValueError("Confirmation required")

            return revoke_review(db_path, p, str(document_id))

        return execute(request, require_session, operation)

    @router.get("/reviews/{document_id}")
    def review(document_id: UUID, request: Request):
        return execute(
            request,
            require_session,
            lambda p: get_review(db_path, p, str(document_id)),
        )

    @router.get("/reviews/{document_id}/history")
    def history(document_id: UUID, request: Request):
        return execute(
            request,
            require_session,
            lambda p: {"history": review_history(db_path, p, str(document_id))},
        )


def create_finance_router(db_path, require_session):
    router = APIRouter(prefix="/api/v2")

    register_review_routes(router, db_path, require_session)

    @router.post("/finance/entries", status_code=201)
    def create(payload: EntryRequest, request: Request):
        return execute(
            request,
            require_session,
            lambda p: create_entry(
                db_path,
                p,
                str(UUID(payload.document_id)),
                payload.direction,
                payload.booking_date,
                category=payload.category,
                note=payload.note,
                confirmed=payload.confirmed,
            ),
        )

    @router.get("/finance/entries")
    def entries(request: Request):
        return execute(
            request,
            require_session,
            lambda p: {"entries": list_entries(db_path, p)},
        )

    @router.get("/finance/entries/{entry_id}")
    def entry(entry_id: UUID, request: Request):
        return execute(
            request,
            require_session,
            lambda p: get_entry(db_path, p, str(entry_id)),
        )

    @router.post("/finance/entries/{entry_id}/payments")
    def payment(
        entry_id: UUID,
        payload: PaymentRequest,
        request: Request,
    ):
        return execute(
            request,
            require_session,
            lambda p: record_payment(
                db_path,
                p,
                str(entry_id),
                payload.amount,
                payload.payment_date,
                payload.reference,
                confirmed=payload.confirmed,
            ),
        )

    @router.post("/finance/entries/{entry_id}/cancel")
    def cancel(
        entry_id: UUID,
        payload: CancelRequest,
        request: Request,
    ):
        return execute(
            request,
            require_session,
            lambda p: cancel_entry(
                db_path,
                p,
                str(entry_id),
                payload.reason,
                confirmed=payload.confirmed,
            ),
        )

    @router.get("/finance/analytics")
    def analytics(
        request: Request,
        date_from: str,
        date_to: str,
    ):
        return execute(
            request,
            require_session,
            lambda p: finance_analytics(db_path, p, date_from, date_to),
        )

    return router
