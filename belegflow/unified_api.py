from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field

from .assistant_api import execute
from .chat_memory import (
    create_session,
    delete_session,
    get_history,
    list_sessions,
)
from .orchestrator import orchestrate


class UnifiedChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=4000)
    session_id: UUID | None = None


class SessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(
        default="Neuer Chat",
        min_length=1,
        max_length=120,
    )


def create_unified_router(db_path, require_session):
    router = APIRouter(prefix="/api/v2")

    @router.post("/chat")
    def chat(payload: UnifiedChatRequest, request: Request):
        return execute(
            request,
            require_session,
            lambda p: orchestrate(
                db_path,
                p,
                payload.question,
                session_id=(str(payload.session_id) if payload.session_id else None),
            ),
        )

    @router.post("/sessions", status_code=201)
    def create(payload: SessionRequest, request: Request):
        return execute(
            request,
            require_session,
            lambda p: create_session(db_path, p, payload.title),
        )

    @router.get("/sessions")
    def sessions(request: Request):
        return execute(
            request,
            require_session,
            lambda p: {"sessions": list_sessions(db_path, p)},
        )

    @router.get("/sessions/{session_id}")
    def history(session_id: UUID, request: Request):
        return execute(
            request,
            require_session,
            lambda p: {
                "session_id": str(session_id),
                "messages": get_history(db_path, p, str(session_id), limit=200),
            },
        )

    @router.delete("/sessions/{session_id}")
    def remove(session_id: UUID, request: Request):
        return execute(
            request,
            require_session,
            lambda p: delete_session(db_path, p, str(session_id)),
        )

    return router
