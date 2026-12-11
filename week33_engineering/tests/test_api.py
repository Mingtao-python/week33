"""Meaningful API, authorization, version, and contract checks."""

import json

import pytest
from fastapi.testclient import TestClient

from api_lab import app as api
from scripts.check_contracts import compare_to_runtime, contract_issues


READER_KEY = "synthetic-reader-key"
WRITER_KEY = "synthetic-writer-key"
LIMITED_KEY = "synthetic-limited-key"
SOUTH_KEY = "synthetic-south-key"
CONFIG = {
    READER_KEY: {"actor_id": "reader-north", "tenant_id": "north", "scopes": ["readings:read"]},
    WRITER_KEY: {"actor_id": "writer-north", "tenant_id": "north", "scopes": ["readings:read", "readings:write"]},
    LIMITED_KEY: {"actor_id": "limited-north", "tenant_id": "north", "scopes": []},
    SOUTH_KEY: {"actor_id": "reader-south", "tenant_id": "south", "scopes": ["readings:read"]},
}


@pytest.fixture(autouse=True)
def reset_lab(monkeypatch):
    monkeypatch.setenv("W33_ENGINEERING_API_KEYS", json.dumps(CONFIG))
    api.records.clear()
    api.records.update({key: value.copy() for key, value in api._seed_records.items()})
    api.next_id = 3


@pytest.fixture
def client():
    return TestClient(api.app)


def headers(key=READER_KEY):
    return {"X-API-Key": key}


def test_v1_get_returns_legacy_field_names(client):
    response = client.get("/api/v1/readings/1", headers=headers())
    assert response.status_code == 200
    assert response.json()["reading_id"] == 1
    assert "value" in response.json()


def test_v2_get_returns_new_field_names(client):
    response = client.get("/api/v2/readings/1", headers=headers())
    assert response.status_code == 200
    assert response.json()["id"] == 1
    assert response.json()["measurement"] == 21.5


def test_v1_create_uses_post_and_returns_201(client):
    response = client.post("/api/v1/readings", headers=headers(WRITER_KEY), json={"label": "rack-a", "value": 22, "unit": "C"})
    assert response.status_code == 201
    assert response.json()["reading_id"] == 3


def test_patch_changes_only_the_requested_field(client):
    response = client.patch("/api/v1/readings/1", headers=headers(WRITER_KEY), json={"value": 23})
    assert response.status_code == 200
    assert response.json()["value"] == 23
    assert response.json()["unit"] == "C"


def test_delete_removes_a_reading(client):
    response = client.delete("/api/v1/readings/1", headers=headers(WRITER_KEY))
    assert response.status_code == 204
    assert client.get("/api/v1/readings/1", headers=headers()).status_code == 404


def test_missing_record_is_not_found(client):
    response = client.get("/api/v1/readings/500", headers=headers())
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_missing_credentials_are_401(client):
    response = client.get("/api/v1/readings/1")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "ApiKey"


def test_invalid_credentials_are_401(client):
    response = client.get("/api/v1/readings/1", headers={"X-API-Key": "wrong"})
    assert response.status_code == 401


def test_valid_credentials_allow_a_scoped_read(client):
    assert client.get("/api/v1/readings/1", headers=headers()).status_code == 200


def test_authenticated_actor_without_scope_gets_403(client):
    response = client.get("/api/v1/readings/1", headers=headers(LIMITED_KEY))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_other_tenant_cannot_discover_reading_existence(client):
    response = client.get("/api/v1/readings/1", headers=headers(SOUTH_KEY))
    assert response.status_code == 404
    assert response.json()["error"]["message"] == "Reading not found"


def test_v1_additive_optional_note_keeps_old_client_fields(client):
    response = client.get("/api/v1/readings/1", headers=headers())
    old_client_fields = {key: response.json()[key] for key in ("reading_id", "label", "value", "unit")}
    assert old_client_fields == {"reading_id": 1, "label": "bench-a", "value": 21.5, "unit": "C"}
    assert response.json()["note"] is None


def test_v2_renames_value_field_as_documented_breaking_change(client):
    response = client.get("/api/v2/readings/1", headers=headers())
    assert "measurement" in response.json()
    assert "value" not in response.json()


def test_extra_input_field_is_rejected(client):
    response = client.post("/api/v1/readings", headers=headers(WRITER_KEY), json={"label": "rack", "value": 20, "unit": "C", "tenant_id": "south"})
    assert response.status_code == 422


def test_wrong_input_type_is_rejected(client):
    response = client.post("/api/v1/readings", headers=headers(WRITER_KEY), json={"label": "rack", "value": "hot", "unit": "C"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"


def test_out_of_range_value_is_rejected(client):
    response = client.post("/api/v1/readings", headers=headers(WRITER_KEY), json={"label": "rack", "value": 1001, "unit": "C"})
    assert response.status_code == 422


def test_empty_patch_is_rejected(client):
    assert client.patch("/api/v1/readings/1", headers=headers(WRITER_KEY), json={}).status_code == 422


def test_error_body_does_not_expose_stack_or_credentials(client):
    body = client.get("/api/v1/readings/1", headers={"X-API-Key": "secret-looking-invalid-value"}).text
    assert "Traceback" not in body
    assert "secret-looking-invalid-value" not in body
    assert "KeyError" not in body


def test_openapi_operation_ids_are_unique():
    schema = api.app.openapi()
    ids = [op["operationId"] for methods in schema["paths"].values() for op in methods.values() if "operationId" in op]
    assert len(ids) == len(set(ids))


def test_openapi_operations_have_response_contracts():
    assert contract_issues(api.app.openapi()) == []


def test_openapi_declares_api_key_authentication():
    schema = api.app.openapi()
    assert "APIKeyHeader" in schema["components"]["securitySchemes"]
    assert all(operation.get("security") for methods in schema["paths"].values() for operation in methods.values())


def test_openapi_documents_match_both_live_versions():
    from scripts.export_openapi import export
    from scripts.check_contracts import check_all
    export()
    result = check_all()
    assert result["versions"]["v1"]["valid"]
    assert result["versions"]["v2"]["valid"]


def test_mutated_document_contract_is_detected():
    live = api.app.openapi()
    mutated = json.loads(json.dumps(live))
    path = next(iter(mutated["paths"]))
    method = next(iter(mutated["paths"][path]))
    mutated["paths"][path][method]["operationId"] = "silently_changed"
    assert compare_to_runtime(mutated, live)
