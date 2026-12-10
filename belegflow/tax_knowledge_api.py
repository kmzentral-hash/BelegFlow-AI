
from collections import deque
from threading import Lock
from time import monotonic
from typing import TypeVar
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StrictBool, ValidationError
from starlette.concurrency import run_in_threadpool

from .assistant_api import execute
from .tax_knowledge import (
    MAX_SOURCE_CHARS, get_source, import_knowledge, list_sources, review_source,
)

MAX_REQUEST_BYTES = 80000
MAX_WRITES_PER_MINUTE = 8
Payload = TypeVar("Payload", bound=BaseModel)


class ImportSource(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    title: str = Field(min_length=1, max_length=250)
    source_url: str = Field(min_length=1, max_length=2048)
    category: str = Field(min_length=1, max_length=100)
    reference_date: str = Field(min_length=10, max_length=10)
    rights_note: str = Field(min_length=1, max_length=1000)
    content: str = Field(min_length=1, max_length=MAX_SOURCE_CHARS)


class ReviewSource(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    content_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    confirmed: StrictBool


async def parse_payload(request: Request, model: type[Payload]) -> Payload:
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise HTTPException(415, "Content-Type must be application/json")

    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_REQUEST_BYTES:
            raise HTTPException(413, "Source request too large")
        body.extend(chunk)

    try:
        return model.model_validate_json(body)
    except ValidationError:
        # Private source text must not be echoed even in validation errors.
        raise HTTPException(422, "Invalid source fields") from None


def create_tax_knowledge_router(db_path, require_session):
    router = APIRouter(prefix="/api/v2/knowledge-sources")
    writes: deque[float] = deque()
    writes_lock = Lock()

    def charge_write():
        with writes_lock:
            now = monotonic()
            while writes and writes[0] <= now - 60:
                writes.popleft()
            if len(writes) >= MAX_WRITES_PER_MINUTE:
                raise HTTPException(429, "Too many source changes; retry in one minute")
            writes.append(now)

    @router.get("")
    def source_list(request: Request):
        return execute(request, require_session, lambda p: {"sources": list_sources(db_path, p)}, locked=False)

    @router.get("/{source_id}")
    def source_detail(source_id: UUID, request: Request):
        return execute(request, require_session, lambda p: get_source(db_path, p, str(source_id)), locked=False)

    @router.post("", status_code=201)
    async def source_import(request: Request):
        require_session(request)
        payload = await parse_payload(request, ImportSource)

        def operation(p):
            charge_write()
            return import_knowledge(db_path, p, **payload.model_dump())

        return await run_in_threadpool(execute, request, require_session, operation, locked=False)

    @router.post("/{source_id}/review")
    async def source_review(source_id: UUID, request: Request):
        require_session(request)
        payload = await parse_payload(request, ReviewSource)
        if payload.confirmed is not True:
            raise HTTPException(422, "Explicit review confirmation required")

        def operation(p):
            charge_write()
            return review_source(db_path, p, str(source_id), payload.content_hash)

        return await run_in_threadpool(execute, request, require_session, operation)

    return router
