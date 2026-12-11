"""Versioned synthetic AI API Platform with persistent, tenant-scoped retrieval."""

from __future__ import annotations

import json
import os
from pathlib import Path
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, ConfigDict, Field

from knowledge_store import KnowledgeStore


class Actor(BaseModel):
    actor_id: str
    tenant_id: str
    scopes: frozenset[str]


class DocumentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=2, max_length=120)
    content: str = Field(min_length=2, max_length=4000)
    category: str = Field(min_length=1, max_length=48)


class SearchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=2, max_length=500)
    category: str | None = Field(default=None, min_length=1, max_length=48)
    limit: int = Field(default=5, ge=1, le=10)


class DocumentV1(BaseModel):
    document_id: int
    title: str
    content: str
    category: str
    created_at: str
    summary: str | None = None


class DocumentV2(BaseModel):
    id: int
    title: str
    snippet: str
    metadata: dict[str, str]
    created_at: str


class ListV1(BaseModel):
    items: list[DocumentV1]
    limit: int
    offset: int
    next_offset: int | None


class ListV2(BaseModel):
    data: list[DocumentV2]
    page: dict[str, int | None]


class SearchMatchV1(BaseModel):
    document_id: int
    title: str
    content: str
    category: str
    score: float


class SearchResultV2(BaseModel):
    id: int
    title: str
    snippet: str
    metadata: dict[str, str]
    relevance: float


class SearchV1(BaseModel):
    query: str
    method: str
    matches: list[SearchMatchV1]
    context: str


class SearchV2(BaseModel):
    query: str
    method: str
    results: list[SearchResultV2]
    context: str


api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def authenticate(api_key: str | None = Depends(api_key_header)) -> Actor:
    """Authenticate from server configuration; callers cannot submit scopes."""
    try:
        key_map = json.loads(os.environ.get("W33_PRODUCT_A_KEYS", "{}"))
    except json.JSONDecodeError:
        key_map = {}
    identity = key_map.get(api_key) if api_key else None
    if not identity:
        raise HTTPException(401, "Missing or invalid credentials", headers={"WWW-Authenticate": "ApiKey"})
    return Actor(
        actor_id=str(identity.get("actor_id", "demo")),
        tenant_id=str(identity.get("tenant_id", "")),
        scopes=frozenset(identity.get("scopes", [])),
    )


def require_scope(actor: Actor, scope: str) -> None:
    if scope not in actor.scopes:
        raise HTTPException(403, "Permission denied")


def get_store(request: Request) -> KnowledgeStore:
    return request.app.state.store


def create_app(database_path: str | Path | None = None) -> FastAPI:
    if database_path is None:
        database_path = Path(__file__).with_name("data") / "platform.sqlite3"
    application = FastAPI(title="Synthetic Learning AI API Platform", version="1.0.0")
    application.state.store = KnowledgeStore(database_path)
    application.state.audit_events = []

    @application.middleware("http")
    async def request_audit(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", str(uuid4()))[:80]
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        # Record request metadata only. Never copy headers, query text, or bodies.
        application.state.audit_events.append({
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
        })
        return response

    @application.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        code = {401: "unauthorized", 403: "forbidden", 404: "not_found", 422: "invalid_request", 504: "retrieval_timeout"}.get(exc.status_code, "request_failed")
        return JSONResponse(
            status_code=exc.status_code,
            headers=exc.headers,
            content={"error": {"code": code, "message": str(exc.detail), "request_id": getattr(request.state, "request_id", "unknown")}},
        )

    @application.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content={"error": {"code": "invalid_request", "message": "Check the request fields and types.", "request_id": getattr(request.state, "request_id", "unknown")}},
        )

    @application.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "internal_error", "message": "The request could not be completed.", "request_id": getattr(request.state, "request_id", "unknown")}},
        )

    @application.post("/api/v1/documents", response_model=DocumentV1, status_code=201, operation_id="v1_create_document")
    def create_document_v1(payload: DocumentInput, actor: Actor = Depends(authenticate), store: KnowledgeStore = Depends(get_store)):
        require_scope(actor, "documents:write")
        return store.create_document(actor.tenant_id, actor.actor_id, **payload.model_dump())

    @application.get("/api/v1/documents", response_model=ListV1, operation_id="v1_list_documents")
    def list_documents_v1(
        limit: int = Query(default=10, ge=1, le=50),
        offset: int = Query(default=0, ge=0),
        category: str | None = Query(default=None, max_length=48),
        actor: Actor = Depends(authenticate), store: KnowledgeStore = Depends(get_store),
    ):
        require_scope(actor, "documents:read")
        items = store.list_documents(actor.tenant_id, limit + 1, offset, category)
        has_more = len(items) > limit
        return {"items": items[:limit], "limit": limit, "offset": offset, "next_offset": offset + limit if has_more else None}

    @application.get("/api/v1/documents/{document_id}", response_model=DocumentV1, operation_id="v1_get_document")
    def get_document_v1(document_id: int, actor: Actor = Depends(authenticate), store: KnowledgeStore = Depends(get_store)):
        require_scope(actor, "documents:read")
        document = store.get_document(actor.tenant_id, document_id)
        if document is None:
            raise HTTPException(404, "Document not found")
        return document

    @application.delete("/api/v1/documents/{document_id}", status_code=204, operation_id="v1_delete_document")
    def delete_document_v1(document_id: int, actor: Actor = Depends(authenticate), store: KnowledgeStore = Depends(get_store)):
        require_scope(actor, "documents:write")
        if not store.delete_document(actor.tenant_id, document_id):
            raise HTTPException(404, "Document not found")

    @application.post("/api/v1/knowledge/search", response_model=SearchV1, operation_id="v1_semantic_search")
    def semantic_search_v1(payload: SearchInput, actor: Actor = Depends(authenticate), store: KnowledgeStore = Depends(get_store)):
        require_scope(actor, "ai:search")
        try:
            matches = store.semantic_search(actor.tenant_id, payload.query, payload.limit, payload.category)
        except TimeoutError:
            raise HTTPException(504, "Retrieval took too long") from None
        context = "\n\n".join(match["content"] for match in matches)
        return {"query": payload.query, "method": "hashed local vectors + cosine similarity", "matches": matches, "context": context}

    @application.get("/api/v2/documents", response_model=ListV2, operation_id="v2_list_documents")
    def list_documents_v2(
        limit: int = Query(default=10, ge=1, le=50),
        offset: int = Query(default=0, ge=0),
        category: str | None = Query(default=None, max_length=48),
        actor: Actor = Depends(authenticate), store: KnowledgeStore = Depends(get_store),
    ):
        require_scope(actor, "documents:read")
        items = store.list_documents(actor.tenant_id, limit + 1, offset, category)
        has_more = len(items) > limit
        data = [{"id": row["document_id"], "title": row["title"], "snippet": row["content"], "metadata": {"category": row["category"]}, "created_at": row["created_at"]} for row in items[:limit]]
        return {"data": data, "page": {"limit": limit, "offset": offset, "next_offset": offset + limit if has_more else None}}

    @application.get("/api/v2/documents/{document_id}", response_model=DocumentV2, operation_id="v2_get_document")
    def get_document_v2(document_id: int, actor: Actor = Depends(authenticate), store: KnowledgeStore = Depends(get_store)):
        require_scope(actor, "documents:read")
        document = store.get_document(actor.tenant_id, document_id)
        if document is None:
            raise HTTPException(404, "Document not found")
        return {"id": document["document_id"], "title": document["title"], "snippet": document["content"], "metadata": {"category": document["category"]}, "created_at": document["created_at"]}

    @application.post("/api/v2/documents", response_model=DocumentV2, status_code=201, operation_id="v2_create_document")
    def create_document_v2(payload: DocumentInput, actor: Actor = Depends(authenticate), store: KnowledgeStore = Depends(get_store)):
        require_scope(actor, "documents:write")
        document = store.create_document(actor.tenant_id, actor.actor_id, **payload.model_dump())
        return {"id": document["document_id"], "title": document["title"], "snippet": document["content"], "metadata": {"category": document["category"]}, "created_at": document["created_at"]}

    @application.post("/api/v2/knowledge/search", response_model=SearchV2, operation_id="v2_semantic_search")
    def semantic_search_v2(payload: SearchInput, actor: Actor = Depends(authenticate), store: KnowledgeStore = Depends(get_store)):
        require_scope(actor, "ai:search")
        try:
            matches = store.semantic_search(actor.tenant_id, payload.query, payload.limit, payload.category)
        except TimeoutError:
            raise HTTPException(504, "Retrieval took too long") from None
        results = [{"id": item["document_id"], "title": item["title"], "snippet": item["content"], "metadata": {"category": item["category"]}, "relevance": item["score"]} for item in matches]
        context = "\n\n".join(item["snippet"] for item in results)
        return {"query": payload.query, "method": "hashed local vectors + cosine similarity", "results": results, "context": context}

    return application


app = create_app()
