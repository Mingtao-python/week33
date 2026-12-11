# Product A — Synthetic Learning AI API Platform

This local API helps two fictional learning studios store and retrieve short study notes. It combines SQLite persistence carried forward from Week 32 with a small retrieval feature: text is mapped to deterministic hashed vectors and ranked with cosine similarity. The endpoint returns source passages as context; it does not generate an answer or call a hosted model. This is a real, content-dependent retrieval baseline, not a trained language model.

## User journeys

1. A teacher signs in with a synthetic API key, adds a study note, and sees it in the document list. Committed notes survive closing and reopening the SQLite database.
2. A student or teacher searches a question and receives ranked notes plus source context for review.
3. A user from Studio B can search only Studio B's data; an ID from Studio A appears not found.

## Run

Use Python 3.12 or later from this directory:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:W33_PRODUCT_A_KEYS='{"writer-key":{"actor_id":"demo-teacher-a","tenant_id":"studio-a","scopes":["documents:read","documents:write","ai:search"]}}'
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8021
```

Open `http://127.0.0.1:8021/docs`. All included notes and identities are synthetic. The API binds to loopback; do not expose it publicly. `.env.example` contains placeholders only.

## API versions

V1 uses `/api/v1/documents` and `/api/v1/knowledge/search`. It returns `document_id`, `content`, and `matches`. V2 is live alongside V1 under `/api/v2`; it returns `id`, `snippet`, nested `metadata`, and `results`. V1's optional nullable `summary` is an additive change. See `docs/migration.md` for the breaking field rename and migration path.

For request examples, error meanings, authentication setup, and versioned responses, see `docs/quick_start.md`.

Key endpoints:

| Method and route | Scope | Success |
|---|---|---|
| `GET /api/v1/documents` | `documents:read` | `200`, filtered page |
| `POST /api/v1/documents` | `documents:write` | `201`, persisted note |
| `GET /api/v1/documents/{id}` | `documents:read` | `200` or tenant-scoped `404` |
| `DELETE /api/v1/documents/{id}` | `documents:write` | `204` |
| `POST /api/v1/knowledge/search` | `ai:search` | `200`, ranked source context |

The V2 collection, item, create, and search routes use migrated response names. Both OpenAPI specs are in `docs/openapi_v1.json` and `docs/openapi_v2.json`.

## Tests and operational evidence

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/export_openapi.py
```

The test suite covers persistence, both API versions, retrieval behavior, authentication, separate scopes, tenant isolation, pagination, validation, failure/timeout behavior, safe errors and log redaction. Results use temp SQLite files; no test writes a real user's data.

## Security and known limits

The API key is resolved from the server-side `W33_PRODUCT_A_KEYS` map. That map sets both tenant and scopes; request bodies cannot set either. Authentication identifies the configured actor, while authorization checks each requested action's scope and tenant. Errors include a request ID but omit exception details. Audit events record only request IDs, method, path and status—not keys, prompts, or bodies.

This is a local demonstration, not production authentication. It has no TLS, key rotation, secrets manager, rate limiting, backup automation or generated-language answer. The hashed vectorizer and small synthetic corpus are an interpretable retrieval baseline; search quality must be measured on a separate relevant corpus before use beyond a demo.

## Reuse from Week 32

`vectors.py` reuses the Week 32 Product A `cosine_similarity` helper unchanged. Week 33 adds hashed text embedding, a versioned API, response contracts, synthetic tenant identity and scopes, safe errors, and API-level tests. The SQLite schema and API are Week 33 adaptations, not copied Week 32 interfaces.
