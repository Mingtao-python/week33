# Product A architecture

```text
HTTP client
  -> X-API-Key authentication from server config
  -> tenant + scope authorization
  -> request model and bounds
  -> version-specific resource or semantic retrieval route
  -> SQLite tenant-scoped query + stored vector
  -> Week 32 cosine helper
  -> versioned response model + request metadata audit
```

The retrieval endpoint uses content-derived hashed word and adjacent-word vectors. SQLite stores note metadata and those vectors. The tenant filter is in every document query before rows are returned to application code. The cosine implementation is reused from Week 32 Product A. This is a deterministic local retrieval baseline; it does not call an external model or fabricate a generated answer.
