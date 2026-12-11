"""Product acceptance tests for auth, persistence, versions, and retrieval."""

import json

import pytest
from fastapi.testclient import TestClient

from app import create_app


KEYS = {
    "reader-a": {"actor_id": "teacher-a", "tenant_id": "studio-a", "scopes": ["documents:read", "ai:search"]},
    "writer-a": {"actor_id": "teacher-a", "tenant_id": "studio-a", "scopes": ["documents:read", "documents:write", "ai:search"]},
    "reader-b": {"actor_id": "teacher-b", "tenant_id": "studio-b", "scopes": ["documents:read", "ai:search"]},
    "writer-b": {"actor_id": "teacher-b", "tenant_id": "studio-b", "scopes": ["documents:read", "documents:write", "ai:search"]},
    "no-ai": {"actor_id": "viewer-a", "tenant_id": "studio-a", "scopes": ["documents:read"]},
    "no-read": {"actor_id": "writer-only", "tenant_id": "studio-a", "scopes": ["documents:write"]},
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("W33_PRODUCT_A_KEYS", json.dumps(KEYS))
    application = create_app(tmp_path / "product.sqlite3")
    with TestClient(application, raise_server_exceptions=False) as test_client:
        yield test_client
    application.state.store.close()


def auth(key="reader-a"):
    return {"X-API-Key": key}


def test_list_returns_persisted_documents(client):
    response = client.get("/api/v1/documents", headers=auth())
    assert response.status_code == 200
    assert len(response.json()["items"]) >= 3


def test_get_v1_uses_legacy_document_id_field(client):
    response = client.get("/api/v1/documents/1", headers=auth())
    assert response.status_code == 200
    assert response.json()["document_id"] == 1


def test_get_v2_uses_new_nested_metadata_shape(client):
    response = client.get("/api/v2/documents/1", headers=auth())
    assert response.status_code == 200
    assert response.json()["id"] == 1
    assert response.json()["metadata"]["category"] == "biology"
    assert "document_id" not in response.json()


def test_create_document_returns_201(client):
    response = client.post("/api/v1/documents", headers=auth("writer-a"), json={"title": "Cell Review", "content": "Cells exchange materials across a membrane.", "category": "biology"})
    assert response.status_code == 201
    assert response.json()["title"] == "Cell Review"


def test_created_document_survives_database_reopen(client):
    path = client.app.state.store.path
    created = client.post("/api/v1/documents", headers=auth("writer-a"), json={"title": "Persistent Note", "content": "This note stays in SQLite after the process is reopened.", "category": "notes"}).json()
    client.app.state.store.close()
    from knowledge_store import KnowledgeStore
    reopened = KnowledgeStore(path)
    found = reopened.get_document("studio-a", created["document_id"])
    assert found["title"] == "Persistent Note"
    reopened.close()


def test_missing_api_key_is_401(client):
    assert client.get("/api/v1/documents").status_code == 401


def test_invalid_api_key_is_401(client):
    assert client.get("/api/v1/documents", headers=auth("invalid")).status_code == 401


def test_valid_key_can_read(client):
    assert client.get("/api/v1/documents/1", headers=auth()).status_code == 200


def test_identity_without_read_scope_is_forbidden(client):
    response = client.get("/api/v1/documents", headers=auth("no-read"))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_reader_without_write_scope_cannot_create(client):
    response = client.post("/api/v1/documents", headers=auth(), json={"title": "Blocked", "content": "Reader cannot add this.", "category": "test"})
    assert response.status_code == 403


def test_cross_tenant_get_is_hidden_as_not_found(client):
    response = client.get("/api/v1/documents/1", headers=auth("reader-b"))
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_cross_tenant_search_never_returns_other_tenant_text(client):
    response = client.post("/api/v1/knowledge/search", headers=auth("reader-b"), json={"query": "cell membrane materials"})
    assert response.status_code == 200
    assert all("membrane" not in match["content"].lower() for match in response.json()["matches"])
    assert all(match["category"] == "private" for match in response.json()["matches"])


def test_ai_search_uses_query_and_returns_ranked_context(client):
    response = client.post("/api/v1/knowledge/search", headers=auth(), json={"query": "cell membrane controls entry and exit"})
    assert response.status_code == 200
    body = response.json()
    assert body["method"] == "hashed local vectors + cosine similarity"
    assert body["matches"][0]["title"] == "Cell Membranes"
    assert "enter and leave" in body["context"]


def test_ai_search_v2_uses_migrated_result_contract(client):
    response = client.post("/api/v2/knowledge/search", headers=auth(), json={"query": "plants use light to make glucose"})
    assert response.status_code == 200
    assert response.json()["results"][0]["title"] == "Plant Energy"
    assert "matches" not in response.json()


def test_ai_scope_is_required(client):
    response = client.post("/api/v1/knowledge/search", headers=auth("no-ai"), json={"query": "cell biology"})
    assert response.status_code == 403


def test_ai_retrieval_timeout_has_safe_504(client, monkeypatch):
    def time_out(*args, **kwargs):
        raise TimeoutError("synthetic slow retrieval")
    monkeypatch.setattr(client.app.state.store, "semantic_search", time_out)
    response = client.post("/api/v1/knowledge/search", headers=auth(), json={"query": "cell biology"})
    assert response.status_code == 504
    assert response.json()["error"]["code"] == "retrieval_timeout"
    assert "synthetic" not in response.text


def test_ai_retrieval_failure_does_not_leak_details(client, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("synthetic database password detail")
    monkeypatch.setattr(client.app.state.store, "semantic_search", fail)
    response = client.post("/api/v1/knowledge/search", headers=auth(), json={"query": "cell biology"})
    assert response.status_code == 500
    assert "database password" not in response.text
    assert "Traceback" not in response.text


def test_input_validation_rejects_wrong_types(client):
    response = client.post("/api/v1/documents", headers=auth("writer-a"), json={"title": "x", "content": 10, "category": "test"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"


def test_input_validation_rejects_extra_tenant_field(client):
    response = client.post("/api/v1/documents", headers=auth("writer-a"), json={"title": "Attempt", "content": "Should not choose tenant", "category": "test", "tenant_id": "studio-b"})
    assert response.status_code == 422


def test_ai_query_length_and_top_k_are_bounded(client):
    response = client.post("/api/v1/knowledge/search", headers=auth(), json={"query": "valid query", "limit": 100})
    assert response.status_code == 422


def test_category_filter_and_pagination_are_scoped(client):
    response = client.get("/api/v1/documents?limit=1&offset=0&category=biology", headers=auth())
    assert response.status_code == 200
    assert len(response.json()["items"]) == 1
    assert response.json()["next_offset"] == 1


def test_pagination_maximum_is_enforced(client):
    assert client.get("/api/v1/documents?limit=51", headers=auth()).status_code == 422


def test_delete_is_tenant_scoped(client):
    response = client.delete("/api/v1/documents/1", headers=auth("writer-b"))
    assert response.status_code == 404
    assert client.get("/api/v1/documents/1", headers=auth()).status_code == 200


def test_delete_with_write_scope_removes_document(client):
    assert client.delete("/api/v1/documents/1", headers=auth("writer-a")).status_code == 204
    assert client.get("/api/v1/documents/1", headers=auth()).status_code == 404


def test_v1_optional_summary_is_backward_compatible(client):
    result = client.get("/api/v1/documents/1", headers=auth()).json()
    old_client_view = {key: result[key] for key in ("document_id", "title", "content", "category")}
    assert old_client_view["document_id"] == 1
    assert "summary" in result


def test_api_key_scheme_is_documented_in_openapi(client):
    schema = client.app.openapi()
    assert "APIKeyHeader" in schema["components"]["securitySchemes"]
    assert all(operation.get("security") for routes in schema["paths"].values() for operation in routes.values())


def test_audit_events_do_not_store_request_body_or_credentials(client):
    client.post("/api/v1/knowledge/search", headers=auth(), json={"query": "secret synthetic query phrase"})
    audit_text = json.dumps(client.app.state.audit_events)
    assert "secret synthetic query phrase" not in audit_text
    assert "reader-a" not in audit_text


def test_unknown_document_error_is_structured(client):
    response = client.get("/api/v1/documents/99999", headers=auth())
    assert response.status_code == 404
    assert set(response.json()["error"]) == {"code", "message", "request_id"}


def test_openapi_contract_exports_both_versions(client, tmp_path):
    schema = client.app.openapi()
    assert "/api/v1/knowledge/search" in schema["paths"]
    assert "/api/v2/knowledge/search" in schema["paths"]
    assert len(schema["paths"]) >= 6
