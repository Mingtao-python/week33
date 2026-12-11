# Product A test evidence

Run with `python -m pytest -q` from this directory. The suite uses temporary on-disk SQLite databases and five synthetic actors across two tenants. It exercises persistence across close/reopen, both API versions, retrieval, scopes, cross-tenant access, validation, pagination, AI timeout/failure handling, API-key OpenAPI declarations and audit redaction. The final run result is recorded in the root Week 33 delivery report after the full project is verified.
