PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS tenants (
    tenant_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS documents (
    document_id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id TEXT NOT NULL REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    title TEXT NOT NULL CHECK(length(trim(title)) BETWEEN 2 AND 120),
    content TEXT NOT NULL CHECK(length(trim(content)) BETWEEN 2 AND 4000),
    category TEXT NOT NULL CHECK(length(trim(category)) BETWEEN 1 AND 48),
    owner_actor_id TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS document_vectors (
    document_id INTEGER PRIMARY KEY REFERENCES documents(document_id) ON DELETE CASCADE,
    dimensions INTEGER NOT NULL CHECK(dimensions > 0),
    vector_json TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_docs_tenant_category_id
    ON documents(tenant_id, category, document_id);
