# Week 33 — API Contracts, Authentication and AI API Platform

This folder contains the three coding deliverables and the theory assignment for Week 33.

## Projects

- [`week33_engineering/`](week33_engineering/README.md) — isolated API design lab: two live contract versions, OpenAPI exports and consistency checks, API-key authentication, scopes, tenant isolation, a counterexample and timing evidence.
- [`week33_product/product A/`](week33_product/product%20A/README.md) — persistent learning-notes API with tenant-scoped local semantic retrieval, API versions, and synthetic identity/scopes.
- [`week33_product/product B/`](week33_product/product%20B/README.md) — local reproduction of Open Library issue #12683, comparing the FastAPI cookie-security helper with manual OpenAPI patching.
- `Week33_Theory_Assignment.docx` — answered after the code projects; review the responses and revise them in your own words before submission, as the assignment requests original work.

## Test commands

Run each project's tests from its own directory:

```powershell
python -m pytest -q
```

Engineering generates its OpenAPI contracts with `python scripts/export_openapi.py` and checks them with `python scripts/check_contracts.py`. Product A also exports both API versions. Product B generates the selected cookie-auth OpenAPI document with `python scripts/export_openapi.py`.

All included users, API keys, cookies, readings, and documents are synthetic. Each project documents its own setup, security boundaries, outputs, and known limitations.
