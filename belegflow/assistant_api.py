from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from .assistant import ask, financial_summary
from .knowledge import (
    get_knowledge,
    initialize_knowledge,
    process_document,
    semantic_search,
)
from .operation_lock import AI_LOCK


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=4000)
    mode: Literal["expert", "documents", "summary"] = "documents"


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=600)
    limit: int = Field(default=5, ge=1, le=20)


def execute(request, require_session, operation, locked=True):
    password = require_session(request)
    acquired = False

    if locked:
        acquired = AI_LOCK.acquire(blocking=False)

        if not acquired:
            raise HTTPException(409, "Operation busy")

    try:
        require_session(request)
        result = operation(password)
        require_session(request)
        return result

    except KeyError:
        raise HTTPException(404, "Record unavailable") from None

    except ValueError:
        raise HTTPException(422, "Validation failed") from None

    except RuntimeError:
        raise HTTPException(503, "Operation failed") from None

    finally:
        if acquired:
            AI_LOCK.release()


def create_router(db_path, require_session):
    router = APIRouter(prefix="/api")

    @router.post("/chat")
    def chat(payload: ChatRequest, request: Request):
        return execute(
            request,
            require_session,
            lambda p: ask(db_path, p, payload.question, payload.mode),
        )

    @router.post("/documents/{document_id}/analyze")
    def analyze(document_id: str, request: Request):
        return execute(
            request,
            require_session,
            lambda p: process_document(db_path, p, document_id),
        )

    @router.get("/documents/{document_id}/knowledge")
    def knowledge(document_id: str, request: Request):
        def operation(p):
            initialize_knowledge(db_path, p)
            return get_knowledge(db_path, p, document_id)

        return execute(request, require_session, operation)

    @router.post("/search")
    def search(payload: SearchRequest, request: Request):
        def operation(p):
            initialize_knowledge(db_path, p)

            return {
                "results": semantic_search(
                    db_path,
                    p,
                    payload.query,
                    payload.limit,
                )
            }

        return execute(request, require_session, operation)

    @router.get("/finance/summary")
    def summary(request: Request):
        return execute(
            request,
            require_session,
            lambda p: financial_summary(db_path, p),
        )

    return router
