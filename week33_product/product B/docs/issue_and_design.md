# Issue source and solution comparison

## Source checked

Open Library issue [#12683, “Indicate cookie-based authentication in FastAPI OpenAPI schema”](https://github.com/internetarchive/openlibrary/issues/12683) was opened on 8 May 2026. I checked the public issue page on 11 December 2026; GitHub marks it **Closed** and links a follow-up item, #12717. The source issue describes runtime cookie validation that is not represented as an OpenAPI security scheme. Its proposal is to use FastAPI's `APIKeyCookie` (`auto_error=False`) to declare the cookie scheme while retaining separate optional and required authentication functions.

This Week 33 project is a local synthetic reproduction. It does not modify Open Library, use its user data, or claim to resolve the upstream issue.

## Candidate A — FastAPI security helper (selected)

Use `APIKeyCookie(name="session", auto_error=False)` as the optional cookie extractor. Keep the existing session-to-user validator and a separate required-auth dependency that returns 401 when no valid user exists. FastAPI publishes the cookie security scheme. For the optional `/api/me` route, an explicit OpenAPI expression allows either anonymous access or a valid cookie.

**Benefits:** the runtime extractor and OpenAPI security scheme share one declaration; the optional/required split remains visible and testable. **Cost:** the optional route needs a small explicit OpenAPI security expression so clients see anonymous access as an alternative. Cookie protections at login/session creation (HttpOnly, Secure, SameSite, expiry and rotation) remain the responsibility of the real application.

## Candidate B — manual OpenAPI patch

Read `request.cookies` directly, preserve the same runtime validation, then override `app.openapi()` to add `components.securitySchemes.SessionCookie` and per-operation requirements. The optional route must list anonymous access as an alternative.

**Benefits:** can retrofit docs without changing existing cookie-reading code. **Risks:** hand-maintained operation paths can drift from runtime routes, custom OpenAPI generation has to track FastAPI changes, and tests must catch stale security entries. It can document auth but cannot implement runtime auth by itself.

## Decision and observations

Candidate A is selected because the security helper links the runtime extractor to the generated schema. Both candidates pass the same synthetic runtime truth table: anonymous optional request, valid optional session, missing/invalid required session, valid required session, and cross-tenant access. Both document the required cookie route and optional anonymous-or-cookie behavior. The helper solution needs less custom schema plumbing and is easier to maintain here.

`tests/test_product_b.py` runs those cases against both app variants and compares responses. It also checks the OpenAPI scheme, required operation, optional operation alternatives, public operation, safe errors and unique operation IDs. See `docs/evidence_report.md` and the generated `docs/openapi.json`.
