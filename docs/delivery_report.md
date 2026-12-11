# Week 33 coding delivery report

## Engineering lab

- Scenario: synthetic instrument readings, not the course's plant/greenhouse example.
- Versions: V1 and V2 run concurrently; V2 renames public fields while V1 has an additive nullable field.
- Security: `X-API-Key` authentication, separate scopes, tenant-owned reads, uniform errors, no exception details.
- Evidence: **23 passing tests**; two OpenAPI files; checker confirms unique operation IDs, response contracts, security declarations and route parity; injected mismatch detected.
- Timing: 100 valid-key and 100 invalid-key requests on the local in-process client. Valid-key median 2.5071 ms (p95 2.8910 ms, MAD 0.1001 ms); invalid-key median 2.3708 ms (p95 2.8827 ms, MAD 0.1620 ms). One invalid-key outlier reached 15.6039 ms. These are unlike workloads on one machine; no general speed conclusion is drawn.

## Product A

- Persistence: synthetic tenant and document data in SQLite; seeded notes remain after database reopen.
- AI feature: local content-dependent hashed text vectors and cosine-ranked retrieval, returning cited source context. It is not a generative model.
- Security/versioning: server-configured API keys map to scopes and tenants; SQL reads/searches/deletes are tenant-filtered. V1 and V2 are live together with a migration guide and two generated OpenAPI documents.
- Evidence: **29 passing tests**, including authentication, authorization, cross-tenant cases, retrieval normal/failure/timeout paths, persistence, pagination, documentation, and log redaction.

## Product B

- Source: Open Library issue [#12683](https://github.com/internetarchive/openlibrary/issues/12683), checked 11 December 2026; GitHub marks it closed.
- Decision: use FastAPI `APIKeyCookie` with the existing optional/required auth split; explicitly represent the optional operation as anonymous-or-cookie in OpenAPI.
- Evidence: **29 passing test cases** over both candidates, comparing runtime responses and checking required/optional OpenAPI semantics, tenant isolation and safe errors.
- Limit: this is a synthetic local adaptation, not an Open Library patch or production session implementation.

## Overall checks

The three isolated suites contain **81 passing test cases** in total. All credentials, accounts and records are synthetic. Each project has its own README, requirements, repeatable test command and security limitations.
