"""Independent Product B regression suite for cookie auth and OpenAPI parity."""

import json

import pytest
from fastapi.testclient import TestClient

from cookie_api import create_app


SESSIONS = {
    "north-synthetic-session": {"user_id": "reader-north", "tenant_id": "north"},
    "south-synthetic-session": {"user_id": "reader-south", "tenant_id": "south"},
}


def cookie_header(token):
    return {"Cookie": f"session={token}"}


@pytest.fixture(autouse=True)
def configure_sessions(monkeypatch):
    monkeypatch.setenv("W33_PRODUCT_B_SESSIONS", json.dumps(SESSIONS))


@pytest.fixture(params=[False, True], ids=["api-key-cookie-helper", "manual-openapi-patch"])
def client(request):
    application = create_app(manual_openapi=request.param)
    with TestClient(application, raise_server_exceptions=False) as test_client:
        yield test_client


def test_public_route_does_not_require_a_cookie(client):
    response = client.get("/public/status")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_optional_identity_allows_missing_cookie(client):
    response = client.get("/api/me")
    assert response.status_code == 200
    assert response.json() == {"authenticated": False, "user": None}


def test_optional_identity_accepts_a_valid_cookie(client):
    response = client.get("/api/me", headers=cookie_header("north-synthetic-session"))
    assert response.status_code == 200
    assert response.json()["user"]["user_id"] == "reader-north"


def test_required_auth_rejects_missing_cookie(client):
    response = client.get("/private/records/1")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_required_auth_rejects_invalid_cookie(client):
    response = client.get("/private/records/1", headers=cookie_header("not-valid"))
    assert response.status_code == 401


def test_required_auth_accepts_valid_cookie(client):
    response = client.get("/private/records/1", headers=cookie_header("north-synthetic-session"))
    assert response.status_code == 200
    assert response.json()["label"] == "Synthetic North Record"


def test_other_tenant_record_is_not_disclosed(client):
    response = client.get("/private/records/1", headers=cookie_header("south-synthetic-session"))
    assert response.status_code == 404
    assert response.json()["error"]["message"] == "Record not found"


def test_unknown_record_is_not_found(client):
    response = client.get("/private/records/999", headers=cookie_header("north-synthetic-session"))
    assert response.status_code == 404


def test_cookie_security_scheme_is_in_openapi(client):
    schema = client.app.openapi()
    assert schema["components"]["securitySchemes"]["SessionCookie"] == {
        "type": "apiKey", "in": "cookie", "name": "session"
    }


def test_private_operation_is_documented_as_cookie_protected(client):
    schema = client.app.openapi()
    security = schema["paths"]["/private/records/{record_id}"]["get"]["security"]
    assert {"SessionCookie": []} in security


def test_optional_operation_documents_anonymous_or_cookie_access(client):
    schema = client.app.openapi()
    security = schema["paths"]["/api/me"]["get"]["security"]
    assert {} in security
    assert {"SessionCookie": []} in security


def test_public_operation_has_no_cookie_requirement(client):
    schema = client.app.openapi()
    assert not schema["paths"]["/public/status"]["get"].get("security")


def test_error_body_does_not_echo_cookie_or_stack(client):
    response = client.get("/private/records/1", headers=cookie_header("sensitive-invalid-demo"))
    assert "sensitive-invalid-demo" not in response.text
    assert "Traceback" not in response.text


def test_both_candidates_have_same_runtime_auth_truth_table():
    helper = TestClient(create_app(manual_openapi=False), raise_server_exceptions=False)
    manual = TestClient(create_app(manual_openapi=True), raise_server_exceptions=False)
    calls = [
        ("/api/me", None, 200),
        ("/api/me", "north-synthetic-session", 200),
        ("/private/records/1", None, 401),
        ("/private/records/1", "bad-session", 401),
        ("/private/records/1", "north-synthetic-session", 200),
        ("/private/records/1", "south-synthetic-session", 404),
    ]
    for path, token, expected in calls:
        request_headers = cookie_header(token) if token else {}
        helper_response = helper.get(path, headers=request_headers)
        manual_response = manual.get(path, headers=request_headers)
        assert helper_response.status_code == expected
        assert manual_response.status_code == expected
        helper_body = helper_response.json()
        manual_body = manual_response.json()
        for body in (helper_body, manual_body):
            if "error" in body:
                body["error"].pop("request_id", None)
        assert helper_body == manual_body


def test_generated_schema_has_stable_operation_ids(client):
    schema = client.app.openapi()
    operation_ids = [
        operation["operationId"]
        for routes in schema["paths"].values()
        for operation in routes.values()
    ]
    assert len(operation_ids) == len(set(operation_ids))
