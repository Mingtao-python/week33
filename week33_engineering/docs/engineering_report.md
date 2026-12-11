# Engineering Report — Week 33 API Contract Lab

## Purpose and execution

The lab uses synthetic instrument readings to test HTTP semantics and contract boundaries without turning into another product. Run the exact commands in `README.md`; the automated suite uses pytest, FastAPI's TestClient, and fixed synthetic identities. No external service or real credential is used.

## Version difference table

| Contract | V1 | V2 | Compatibility assessment |
|---|---|---|---|
| Read/create/update identifier | `reading_id` | `id` | Rename is breaking for a client that requires `reading_id`. Both paths remain available. |
| Numeric measurement | `value` | `measurement` | Rename is breaking; clients migrate to V2 explicitly. |
| Unit | `unit` | `unit_label` | Rename is breaking. |
| Optional context | nullable `note` | omitted | The nullable V1 addition is backward-compatible for an old client that ignores unknown/optional fields; `test_v1_additive_optional_note_keeps_old_client_fields` verifies the old client projection. |
| Update behavior | `PATCH` partial fields | `PATCH` partial fields | Same method semantics; empty patches are rejected. |

The versions run in parallel. API version paths (`/api/v1`, `/api/v2`) are distinct from the OpenAPI specification version. Contract files are exported to `docs/openapi/openapi_v1.json` and `openapi_v2.json`.

## Endpoint contract

Both versions have `GET` by ID (`200`), `POST` create (`201`), `PATCH` partial update (`200`), and `DELETE` (`204`). Negative responses include `401` missing/invalid key, `403` missing scope, `404` missing or cross-tenant resource, and `422` invalid body. Errors use one shape and include a request ID. The schemas and examples are represented in each generated OpenAPI document.

## Authentication and authorization matrix

| Request condition | Expected | Observed by test |
|---|---:|---|
| No `X-API-Key` | `401 unauthorized` | `test_missing_credentials_are_401` |
| Unknown key | `401 unauthorized` | `test_invalid_credentials_are_401` |
| Valid north reader key with `readings:read` | `200` | `test_valid_credentials_allow_a_scoped_read` |
| Authenticated key with no read scope | `403 forbidden` | `test_authenticated_actor_without_scope_gets_403` |
| Valid south key asks for north record | `404 not_found` | `test_other_tenant_cannot_discover_reading_existence` |

Authentication establishes the actor from server configuration. Authorization separately checks the actor's scope and tenant ownership. Tenant IDs and scopes are never accepted from the request body.

## OpenAPI and documentation consistency

`scripts/export_openapi.py` exports only the routes for each contract version. `scripts/check_contracts.py` checks operation ID uniqueness, successful response descriptions and schemas, the API-key security scheme, and an auth requirement on each operation. It compares documented operations with the corresponding live app routes. The mutation test changes an operation ID and verifies that the mismatch detector reports it. The recorded result is in `docs/contract_check.json`.

## Counterexample experiment

Initial assumption: a valid credential plus a known record ID is sufficient to read that record. A valid south-tenant actor requests north reading `1`; the service returns the same 404 shape used for an unknown reading. A north-tenant actor with a valid key but no `readings:read` scope receives 403. The counterexamples show why identity, permission, and tenant ownership need independent checks.

## Security and timing observation

Only synthetic keys and records are used. Invalid input errors omit Pydantic details; unexpected errors return a generic internal error with a request ID. The auth timing script alternates 100 valid and invalid-key requests after warm-up and records median, p95, min/max, and median absolute deviation. The invalid case exits before record access, so this is not a like-for-like workload. The measurement is descriptive of one local in-process run only; small differences are not generalized.

## Known limitations

Records reset at process restart. The environment JSON configuration is a teaching stand-in, not a managed credential store. There is no TLS, key rotation, database, rate limiting, or durable audit log. The 404 cross-tenant response intentionally hides existence and differs from some internal diagnostic policies. This is a local lab, not a deployable service.
