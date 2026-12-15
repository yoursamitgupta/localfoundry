"""Zero-dependency SQLite persistent conversation & build history store.

Stores general chat threads and per-project coding threads server-side so
mobile and desktop clients stay seamlessly in sync across refreshes and restarts.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SCHEMA = """
CREATE TABLE IF NOT EXISTS threads (
    id TEXT PRIMARY KEY,
    scope TEXT NOT NULL,           -- 'chat' | 'code'
    project TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    thread_id TEXT NOT NULL,
    role TEXT NOT NULL,            -- 'user' | 'assistant' | 'system'
    content TEXT NOT NULL,
    meta_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (thread_id) REFERENCES threads (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_threads_scope_updated ON threads(scope, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_messages_thread_id ON messages(thread_id, id ASC);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class HistoryStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as conn:
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.executescript(SCHEMA)

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def ensure_thread(
        self,
        *,
        thread_id: str | None = None,
        scope: str = "chat",
        project: str = "",
        title: str = "New Conversation",
    ) -> str:
        tid = (thread_id or "").strip() or (f"code-{project}" if scope == "code" and project else f"{scope}-{uuid.uuid4().hex[:10]}")
        now = _now()
        with self._conn() as conn:
            row = conn.execute("SELECT id FROM threads WHERE id = ?", (tid,)).fetchone()
            if not row:
                conn.execute(
                    "INSERT INTO threads (id, scope, project, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (tid, scope, project, title[:120], now, now),
                )
        return tid

    def add_message(
        self,
        thread_id: str,
        *,
        role: str,
        content: str,
        meta: dict[str, Any] | None = None,
        title_hint: str = "",
    ) -> int:
        now = _now()
        meta_str = json.dumps(meta or {})
        with self._conn() as conn:
            cur = conn.execute(
                "INSERT INTO messages (thread_id, role, content, meta_json, created_at) VALUES (?, ?, ?, ?, ?)",
                (thread_id, role, content, meta_str, now),
            )
            if title_hint:
                conn.execute(
                    "UPDATE threads SET title = ?, updated_at = ? WHERE id = ? AND (title = 'New Conversation' OR title = '')",
                    (title_hint.strip()[:80], now, thread_id),
                )
            conn.execute("UPDATE threads SET updated_at = ? WHERE id = ?", (now, thread_id))
            return int(cur.lastrowid)

    def bind_thread_project(self, thread_id: str, project: str) -> None:
        """Associate an auto-created project with an existing coding thread."""
        now = _now()
        with self._conn() as conn:
            conn.execute(
                "UPDATE threads SET project = ?, title = ?, updated_at = ? WHERE id = ?",
                (project, f"Project: {project}", now, thread_id),
            )

    def list_threads(self, *, scope: str | None = None, project: str | None = None, limit: int = 30) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if scope:
            clauses.append("scope = ?")
            params.append(scope)
        if project is not None:
            clauses.append("project = ?")
            params.append(project)
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        sql = f"SELECT id, scope, project, title, created_at, updated_at FROM threads {where} ORDER BY updated_at DESC LIMIT ?"
        params.append(limit)
        with self._conn() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]

    def get_messages(self, thread_id: str, limit: int = 100) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT id, role, content, meta_json, created_at FROM messages WHERE thread_id = ? ORDER BY id ASC LIMIT ?",
                (thread_id, limit),
            ).fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                try:
                    meta = json.loads(r["meta_json"] or "{}")
                except Exception:  # noqa: BLE001
                    meta = {}
                out.append(
                    {
                        "id": r["id"],
                        "role": r["role"],
                        "content": r["content"],
                        "meta": meta,
                        "created_at": r["created_at"],
                    }
                )
            return out

    def clear_thread(self, thread_id: str) -> None:
        with self._conn() as conn:
            conn.execute("DELETE FROM messages WHERE thread_id = ?", (thread_id,))
            conn.execute("UPDATE threads SET updated_at = ? WHERE id = ?", (_now(), thread_id))
