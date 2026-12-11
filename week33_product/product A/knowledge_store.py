"""SQLite-backed synthetic knowledge store using the Week 32 cosine helper."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

from embedding import embed_text
from vectors import cosine_similarity


class KnowledgeStore:
    def __init__(self, path: str | Path):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        schema_path = Path(__file__).with_name("schema.sql")
        self.connection.executescript(schema_path.read_text(encoding="utf-8"))
        self.lock = threading.RLock()
        self.seed_if_empty()

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    def close(self) -> None:
        self.connection.close()

    def seed_if_empty(self) -> None:
        with self.lock:
            count = self.connection.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            if count:
                return
            self.connection.executemany(
                "INSERT OR IGNORE INTO tenants(tenant_id,display_name) VALUES (?,?)",
                [("studio-a", "Synthetic Learning Studio A"), ("studio-b", "Synthetic Learning Studio B")],
            )
            self.connection.commit()
        seeds = [
            ("Cell Membranes", "A cell membrane controls which materials enter and leave a cell. It helps keep the internal environment stable.", "biology", "demo-teacher-a"),
            ("Mitochondria", "Mitochondria release usable energy from nutrients during cellular respiration.", "biology", "demo-teacher-a"),
            ("Plant Energy", "Chloroplasts use light energy to help plants make glucose during photosynthesis.", "biology", "demo-teacher-a"),
            ("Database Backups", "A reliable backup should be tested by restoring a copy and checking that records remain consistent.", "computing", "demo-teacher-a"),
        ]
        for title, content, category, owner in seeds:
            self.create_document("studio-a", owner, title, content, category)
        self.create_document(
            "studio-b", "demo-teacher-b", "Private Notes",
            "This synthetic record belongs to a different tenant and should stay isolated.",
            "private",
        )

    def create_document(self, tenant_id: str, owner: str, title: str, content: str, category: str) -> dict:
        vector = embed_text(f"{title} {content}")
        with self.lock, self.connection:
            tenant = self.connection.execute("SELECT 1 FROM tenants WHERE tenant_id=?", (tenant_id,)).fetchone()
            if tenant is None:
                raise ValueError("tenant is not configured")
            cursor = self.connection.execute(
                "INSERT INTO documents(tenant_id,title,content,category,owner_actor_id,created_at) VALUES (?,?,?,?,?,?)",
                (tenant_id, title.strip(), content.strip(), category.strip(), owner, self._now()),
            )
            document_id = int(cursor.lastrowid)
            self.connection.execute(
                "INSERT INTO document_vectors(document_id,dimensions,vector_json) VALUES (?,?,?)",
                (document_id, len(vector), json.dumps(vector)),
            )
        return self.get_document(tenant_id, document_id)

    def get_document(self, tenant_id: str, document_id: int) -> dict | None:
        with self.lock:
            row = self.connection.execute(
                "SELECT document_id,title,content,category,created_at FROM documents WHERE tenant_id=? AND document_id=?",
                (tenant_id, document_id),
            ).fetchone()
        return dict(row) if row else None

    def list_documents(self, tenant_id: str, limit: int, offset: int, category: str | None = None) -> list[dict]:
        sql = "SELECT document_id,title,content,category,created_at FROM documents WHERE tenant_id=?"
        params: list[object] = [tenant_id]
        if category:
            sql += " AND category=?"
            params.append(category)
        sql += " ORDER BY document_id LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        with self.lock:
            rows = self.connection.execute(sql, params).fetchall()
        return [dict(row) for row in rows]

    def delete_document(self, tenant_id: str, document_id: int) -> bool:
        with self.lock, self.connection:
            cursor = self.connection.execute(
                "DELETE FROM documents WHERE tenant_id=? AND document_id=?",
                (tenant_id, document_id),
            )
        return cursor.rowcount > 0

    def semantic_search(self, tenant_id: str, query: str, limit: int = 5, category: str | None = None) -> list[dict]:
        query_vector = embed_text(query)
        sql = (
            "SELECT d.document_id,d.title,d.content,d.category,v.vector_json "
            "FROM documents d JOIN document_vectors v ON v.document_id=d.document_id "
            "WHERE d.tenant_id=?"
        )
        params: list[object] = [tenant_id]
        if category:
            sql += " AND d.category=?"
            params.append(category)
        with self.lock:
            rows = self.connection.execute(sql, params).fetchall()
        matches = []
        for row in rows:
            stored_vector = json.loads(row["vector_json"])
            score = cosine_similarity(query_vector, stored_vector)
            matches.append({
                "document_id": row["document_id"],
                "title": row["title"],
                "content": row["content"],
                "category": row["category"],
                "score": round(score, 6),
            })
        return sorted(matches, key=lambda match: (-match["score"], match["document_id"]))[:limit]
