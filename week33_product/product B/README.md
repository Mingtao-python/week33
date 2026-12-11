# Product B — Cookie Auth and OpenAPI Reproduction

This local project reproduces the documentation gap in Open Library issue #12683: runtime cookie validation can protect an endpoint while generated OpenAPI fails to describe the cookie as an authentication scheme. The issue page was checked 11 December 2026 and is marked closed; this is a learning adaptation, not an upstream code change.

## Run

From this directory:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:W33_PRODUCT_B_SESSIONS='{"north-session":{"user_id":"demo-north","tenant_id":"north"},"south-session":{"user_id":"demo-south","tenant_id":"south"}}'
.\.venv\Scripts\python.exe -m uvicorn cookie_api:app --host 127.0.0.1 --port 8022
```

Open `/docs` at `http://127.0.0.1:8022/docs`. The records and session values are synthetic. Do not expose this service publicly.

## Try it

```powershell
curl.exe http://127.0.0.1:8022/api/me
curl.exe -H "Cookie: session=north-session" http://127.0.0.1:8022/private/records/1
```

`/api/me` permits an anonymous request or a valid cookie. `/private/records/{id}` requires a valid session and enforces the tenant boundary. The machine-readable OpenAPI file is `docs/openapi.json`.

## Compare the two solutions

`cookie_api.py` can create both candidates. The chosen default uses FastAPI's `APIKeyCookie` helper and keeps optional and required authentication separate. The manual candidate reads the cookie directly and patches OpenAPI itself. Both runtime and documentation behaviors are covered by tests. See `docs/issue_and_design.md` for trade-offs and `docs/evidence_report.md` for the acceptance evidence.

Run `python -m pytest -q` for the independent Product B regression suite or `python scripts/export_openapi.py` to regenerate the OpenAPI file.

## Limits

This demo validates synthetic session strings only. It does not implement session issuance, cookie attributes, CSRF defenses, persistence, real login, or a production identity provider. The cookie scheme in OpenAPI describes the contract; runtime validation remains necessary.
