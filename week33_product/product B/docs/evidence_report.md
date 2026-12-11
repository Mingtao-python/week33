# Product B evidence report

## Reproduction

Run the app with synthetic sessions as described in `README.md`. `GET /api/me` accepts no cookie and returns an anonymous result, or resolves a valid session. `GET /private/records/{record_id}` requires a valid session and returns only a record in that session's tenant. The same source can build a helper-based candidate and a manual-OpenAPI candidate for comparison.

## Test evidence

Run `python -m pytest -q`. The parametrized suite exercises both candidates, including anonymous and authenticated calls, missing and invalid cookies, private route denial, tenant isolation, cookie security declarations, optional-auth semantics, error redaction, and operation ID stability. `test_both_candidates_have_same_runtime_auth_truth_table` compares responses across six cases.

The OpenAPI document is generated from the selected helper-based application with `python scripts/export_openapi.py`. It includes a cookie API-key security scheme, documents `/private/records/{record_id}` as protected, and models `/api/me` as anonymous or authenticated.

## Limits

All sessions and records are synthetic and local. The app does not set cookies or implement login, logout, CSRF defenses, persistence, real identity verification or a production session store. `HttpOnly`, `Secure`, `SameSite`, expiry and rotation must be addressed by the real session issuer. Passing this reproduction does not prove a change is appropriate for the upstream repository; its maintainers' current code and tests must be checked before proposing a patch.
