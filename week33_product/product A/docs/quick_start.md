# Quick start and API examples

Start the app as described in the README and set a synthetic key that grants `documents:read`, `documents:write`, and `ai:search` for `studio-a`. Swagger UI is at `http://127.0.0.1:8021/docs`; OpenAPI files are exported from the same route definitions.

## Search study notes

```http
POST /api/v1/knowledge/search
X-API-Key: <synthetic-local-key>
Content-Type: application/json

{"query":"how does a cell membrane control materials?","limit":3}
```

Successful V1 response:

```json
{
  "query": "how does a cell membrane control materials?",
  "method": "hashed local vectors + cosine similarity",
  "matches": [
    {"document_id": 1, "title": "Cell Membranes", "content": "...", "category": "biology", "score": 0.6}
  ],
  "context": "..."
}
```

The displayed score is an example of the shape, not a promised fixed value. The actual score depends on the note text and vectorizer. The API returns source passages; it does not generate a claim beyond those notes.

## Create and list a document

```http
POST /api/v1/documents
X-API-Key: <synthetic-local-writer-key>
Content-Type: application/json

{"title":"Water Cycle","content":"Water evaporates, condenses into clouds, and returns as precipitation.","category":"earth-science"}
```

The response is `201 Created` with a `document_id`. List with `GET /api/v1/documents?limit=10&offset=0&category=biology`; the maximum page size is 50. A document can only be read, searched, or deleted through the tenant attached to the authenticated key.

## Authentication and authorization

Send the synthetic key in `X-API-Key`. The server-side environment map resolves the key to actor, tenant, and scopes. A valid key without a route's scope receives `403`; missing/invalid keys receive `401`. A document outside the actor's tenant is returned as `404` to avoid disclosing its existence. Do not send tenant IDs or scopes as client-controlled body fields.

## Error shape

```json
{"error":{"code":"invalid_request","message":"Check the request fields and types.","request_id":"..."}}
```

| Status | Meaning |
|---:|---|
| 401 | Key missing or invalid |
| 403 | Identity is known but the required scope is absent |
| 404 | Document does not exist in this tenant |
| 422 | Input type, bound, or extra-field validation failed |
| 500 | Unexpected internal error; details stay in server diagnostics |
| 504 | Retrieval exceeded its time budget |

Every response carries an `X-Request-ID` for local troubleshooting. Audit metadata does not record keys, request bodies, or search text.
