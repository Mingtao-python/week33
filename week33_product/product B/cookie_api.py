"""Local synthetic reproduction of cookie auth and OpenAPI documentation."""

from __future__ import annotations

import json
import os
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyCookie
from pydantic import BaseModel


class SessionUser(BaseModel):
    user_id: str
    tenant_id: str


RECORDS = {
    1: {"tenant_id": "north", "label": "Synthetic North Record"},
    2: {"tenant_id": "south", "label": "Synthetic South Record"},
}
SESSION_COOKIE = APIKeyCookie(name="session", scheme_name="SessionCookie", auto_error=False)


def get_session_map() -> dict:
    try:
        value = json.loads(os.environ.get("W33_PRODUCT_B_SESSIONS", "{}"))
        return value if isinstance(value, dict) else {}
    except json.JSONDecodeError:
        return {}


def user_from_session(session: str | None) -> SessionUser | None:
    identity = get_session_map().get(session) if session else None
    if not identity:
        return None
    return SessionUser(
        user_id=str(identity.get("user_id", "demo-user")),
        tenant_id=str(identity.get("tenant_id", "")),
    )


def optional_user_from_cookie(session: str | None = Depends(SESSION_COOKIE)) -> SessionUser | None:
    """APIKeyCookie extracts the session while existing validation stays here."""
    return user_from_session(session)


def required_user(user: SessionUser | None = Depends(optional_user_from_cookie)) -> SessionUser:
    if user is None:
        raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate": "Cookie"})
    return user


def optional_user_from_request(request: Request) -> SessionUser | None:
    """Alternative candidate: parse Cookie directly; OpenAPI needs manual work."""
    return user_from_session(request.cookies.get("session"))


def required_user_from_request(user: SessionUser | None = Depends(optional_user_from_request)) -> SessionUser:
    if user is None:
        raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate": "Cookie"})
    return user


def create_app(manual_openapi: bool = False) -> FastAPI:
    application = FastAPI(title="Synthetic Cookie Session API", version="1.0.0")

    @application.middleware("http")
    async def request_id(request: Request, call_next):
        request.state.request_id = request.headers.get("X-Request-ID", str(uuid4()))[:80]
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    @application.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        code = {401: "unauthorized", 404: "not_found"}.get(exc.status_code, "request_failed")
        return JSONResponse(
            status_code=exc.status_code,
            headers=exc.headers,
            content={"error": {"code": code, "message": str(exc.detail), "request_id": getattr(request.state, "request_id", "unknown")}},
        )

    @application.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content={"error": {"code": "invalid_request", "message": "Check the request.", "request_id": getattr(request.state, "request_id", "unknown")}},
        )

    optional_dependency = optional_user_from_request if manual_openapi else optional_user_from_cookie
    required_dependency = required_user_from_request if manual_openapi else required_user

    @application.get("/public/status", operation_id="public_status")
    def public_status():
        return {"status": "ok"}

    @application.get(
        "/api/me",
        operation_id="optional_current_user",
        openapi_extra=None if manual_openapi else {"security": [{}, {"SessionCookie": []}]},
    )
    def current_user(user: SessionUser | None = Depends(optional_dependency)):
        if user is None:
            return {"authenticated": False, "user": None}
        return {"authenticated": True, "user": {"user_id": user.user_id, "tenant_id": user.tenant_id}}

    @application.get("/private/records/{record_id}", operation_id="get_private_record")
    def get_private_record(record_id: int, user: SessionUser = Depends(required_dependency)):
        record = RECORDS.get(record_id)
        if record is None or record["tenant_id"] != user.tenant_id:
            raise HTTPException(404, "Record not found")
        return {"record_id": record_id, "label": record["label"]}

    if manual_openapi:
        original_openapi = application.openapi

        def custom_openapi():
            if application.openapi_schema:
                return application.openapi_schema
            schema = original_openapi()
            schema.setdefault("components", {}).setdefault("securitySchemes", {})[
                "SessionCookie"
            ] = {"type": "apiKey", "in": "cookie", "name": "session"}
            schema["paths"]["/api/me"]["get"]["security"] = [
                {}, {"SessionCookie": []}
            ]
            schema["paths"]["/private/records/{record_id}"]["get"]["security"] = [
                {"SessionCookie": []}
            ]
            application.openapi_schema = schema
            return schema

        application.openapi = custom_openapi

    return application


app = create_app()
