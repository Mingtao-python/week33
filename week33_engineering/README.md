# Week 33 Engineering — API Contract Lab

This local lab tests how HTTP behavior, API versions, OpenAPI documentation, authentication, authorization, and tenant boundaries fit together. Its synthetic scenario is a small instrument-reading service, not the course's plant or greenhouse example. It is an experiment suite, not a finished user product.

## API contract

The same four resource operations are available under `/api/v1` and `/api/v2`:

| Method and route | Meaning | Success | Main errors |
|---|---|---|---|
| `GET /api/{version}/readings/{reading_id}` | Read a tenant-owned reading | `200` with the version's response model | `401`, `403`, `404` |
| `POST /api/{version}/readings` | Create a reading | `201` with created representation | `401`, `403`, `422` |
| `PATCH /api/{version}/readings/{reading_id}` | Partially update a reading | `200` with updated representation | `401`, `403`, `404`, `422` |
| `DELETE /api/{version}/readings/{reading_id}` | Delete a reading | `204` no body | `401`, `403`, `404` |

V1 returns `reading_id`, `value`, and `unit`. V2 returns `id`, `measurement`, `unit_label`, and `revision`; those renamed fields are a breaking change, so both versions remain live. V1's nullable `note` is an additive optional field. Older clients that read only the original fields continue to work.

All errors use `{ "error": { "code", "message", "request_id" } }`. The service does not return exception details. A cross-tenant read returns the same 404 shape as a missing record so the API does not reveal another tenant's record IDs.

## Run locally

Use Python 3.12 or later:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:W33_ENGINEERING_API_KEYS='{"demo-key":{"actor_id":"demo-reader","tenant_id":"north","scopes":["readings:read","readings:write"]}}'
.\.venv\Scripts\python.exe -m uvicorn api_lab.app:app --host 127.0.0.1 --port 8013
```

Open `http://127.0.0.1:8013/docs` or `/openapi.json`. The key and account above are synthetic local test values only. `.env.example` contains placeholders, not credentials. The app binds to loopback and should not be exposed publicly.

## Reproduce the evidence

Run from this directory:

```powershell
.\.venv\Scripts\python.exe scripts/export_openapi.py
.\.venv\Scripts\python.exe scripts/check_contracts.py
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/measure_auth.py
```

The contract check checks unique operation IDs, response descriptions/schemas, API-key requirements, and each version's exported document against the live routes. It also mutates a copy of the live contract to prove the mismatch detector catches a changed operation. Results are saved under `docs/contract_check.json`; timing samples are saved under `artifacts/auth_timing.json`.

## Authentication versus authorization

`X-API-Key` authentication maps a configured synthetic key to an actor and tenant. The actor's scopes are loaded from server-side environment configuration; the request cannot choose a tenant or grant itself a scope. A valid key without `readings:write` receives `403`. A valid reader from the south tenant cannot read a north-tenant record. The demo has no account lifecycle or key rotation and is not production authentication.

## Falsified design assumption

Assumption: “If an API key is valid, the caller can read a known record ID.” Counterexample: a valid south-tenant key requests north reading `1`; the service returns `404` and leaves data unchanged. A second counterexample is a north key with no `readings:read` scope, which receives `403`. Reproduce with tests `test_other_tenant_cannot_discover_reading_existence` and `test_authenticated_actor_without_scope_gets_403`.

## Reuse and limits

This project is independent and uses a synthetic instrument-reading scenario; it does not copy the Week 31/32 application code. Data is in process memory, so a restart resets it. There is no TLS, real user store, database, rate limiting, key rotation, or persistent audit trail. The timing run is a local in-process comparison of two different work paths and cannot support broad performance claims.
