"""A synthetic instrument-reading API used to test contracts and auth boundaries."""

from __future__ import annotations

import json
import os
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, ConfigDict, Field


class Actor(BaseModel):
    actor_id: str
    tenant_id: str
    scopes: frozenset[str]


class ReadingInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str = Field(min_length=2, max_length=60)
    value: float = Field(ge=-1000, le=1000)
    unit: str = Field(min_length=1, max_length=12)


class ReadingV1(BaseModel):
    reading_id: int
    label: str
    value: float
    unit: str
    note: str | None = None


class ReadingV2(BaseModel):
    id: int
    label: str
    measurement: float
    unit_label: str
    revision: int


class ReadingPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str | None = Field(default=None, min_length=2, max_length=60)
    value: float | None = Field(default=None, ge=-1000, le=1000)
    unit: str | None = Field(default=None, min_length=1, max_length=12)


api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
_seed_records = {
    1: {"tenant_id": "north", "label": "bench-a", "value": 21.5, "unit": "C", "note": None, "revision": 1},
    2: {"tenant_id": "south", "label": "bench-b", "value": 19.0, "unit": "C", "note": None, "revision": 1},
}
records = {key: value.copy() for key, value in _seed_records.items()}
next_id = 3


def authenticate(api_key: str | None = Depends(api_key_header)) -> Actor:
    """Resolve a synthetic API key; scopes are trusted only in server config."""
    configured = json.loads(os.environ.get("W33_ENGINEERING_API_KEYS", "{}"))
    identity = configured.get(api_key) if api_key else None
    if identity is None:
        raise HTTPException(401, detail="Missing or invalid credentials", headers={"WWW-Authenticate": "ApiKey"})
    return Actor(
        actor_id=str(identity.get("actor_id", "demo")),
        tenant_id=str(identity.get("tenant_id", "")),
        scopes=frozenset(identity.get("scopes", [])),
    )


def require_scope(actor: Actor, scope: str) -> None:
    if scope not in actor.scopes:
        raise HTTPException(403, detail="Permission denied")


def owned_record(reading_id: int, actor: Actor) -> dict:
    item = records.get(reading_id)
    if item is None or item["tenant_id"] != actor.tenant_id:
        raise HTTPException(404, detail="Reading not found")
    return item


app = FastAPI(title="Synthetic Instrument Readings API", version="1.0.0")


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request.state.request_id = request.headers.get("X-Request-ID", str(uuid4()))[:80]
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    return response


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    code = {401: "unauthorized", 403: "forbidden", 404: "not_found", 409: "conflict"}.get(exc.status_code, "request_failed")
    return JSONResponse(
        status_code=exc.status_code,
        headers=exc.headers,
        content={"error": {"code": code, "message": str(exc.detail), "request_id": getattr(request.state, "request_id", "unknown")}},
    )


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"error": {"code": "invalid_request", "message": "Check the request fields and types.", "request_id": getattr(request.state, "request_id", "unknown")}},
    )


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"error": {"code": "internal_error", "message": "The request could not be completed.", "request_id": getattr(request.state, "request_id", "unknown")}},
    )


def v1_view(reading_id: int, item: dict) -> ReadingV1:
    return ReadingV1(reading_id=reading_id, label=item["label"], value=item["value"], unit=item["unit"], note=item.get("note"))


def v2_view(reading_id: int, item: dict) -> ReadingV2:
    return ReadingV2(id=reading_id, label=item["label"], measurement=item["value"], unit_label=item["unit"], revision=item["revision"])


@app.get("/api/v1/readings/{reading_id}", response_model=ReadingV1, operation_id="v1_get_reading")
def v1_get(reading_id: int, actor: Actor = Depends(authenticate)):
    require_scope(actor, "readings:read")
    return v1_view(reading_id, owned_record(reading_id, actor))


@app.post("/api/v1/readings", response_model=ReadingV1, status_code=201, operation_id="v1_create_reading")
def v1_create(payload: ReadingInput, actor: Actor = Depends(authenticate)):
    global next_id
    require_scope(actor, "readings:write")
    reading_id = next_id
    next_id += 1
    records[reading_id] = {"tenant_id": actor.tenant_id, **payload.model_dump(), "note": None, "revision": 1}
    return v1_view(reading_id, records[reading_id])


@app.patch("/api/v1/readings/{reading_id}", response_model=ReadingV1, operation_id="v1_patch_reading")
def v1_patch(reading_id: int, payload: ReadingPatch, actor: Actor = Depends(authenticate)):
    require_scope(actor, "readings:write")
    item = owned_record(reading_id, actor)
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(422, detail="At least one field is required")
    item.update(changes)
    item["revision"] += 1
    return v1_view(reading_id, item)


@app.delete("/api/v1/readings/{reading_id}", status_code=204, operation_id="v1_delete_reading")
def v1_delete(reading_id: int, actor: Actor = Depends(authenticate)):
    require_scope(actor, "readings:write")
    owned_record(reading_id, actor)
    del records[reading_id]


@app.get("/api/v2/readings/{reading_id}", response_model=ReadingV2, operation_id="v2_get_reading")
def v2_get(reading_id: int, actor: Actor = Depends(authenticate)):
    require_scope(actor, "readings:read")
    return v2_view(reading_id, owned_record(reading_id, actor))


@app.post("/api/v2/readings", response_model=ReadingV2, status_code=201, operation_id="v2_create_reading")
def v2_create(payload: ReadingInput, actor: Actor = Depends(authenticate)):
    global next_id
    require_scope(actor, "readings:write")
    reading_id = next_id
    next_id += 1
    records[reading_id] = {"tenant_id": actor.tenant_id, **payload.model_dump(), "note": None, "revision": 1}
    return v2_view(reading_id, records[reading_id])


@app.patch("/api/v2/readings/{reading_id}", response_model=ReadingV2, operation_id="v2_patch_reading")
def v2_patch(reading_id: int, payload: ReadingPatch, actor: Actor = Depends(authenticate)):
    require_scope(actor, "readings:write")
    item = owned_record(reading_id, actor)
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(422, detail="At least one field is required")
    item.update(changes)
    item["revision"] += 1
    return v2_view(reading_id, item)


@app.delete("/api/v2/readings/{reading_id}", status_code=204, operation_id="v2_delete_reading")
def v2_delete(reading_id: int, actor: Actor = Depends(authenticate)):
    require_scope(actor, "readings:write")
    owned_record(reading_id, actor)
    del records[reading_id]
