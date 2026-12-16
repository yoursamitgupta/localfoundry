"""Persistent Cross-Chat User Memory & Gemini-Style Adaptive Persona."""

from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3
import threading
import time
from typing import Any


def default_memory_db_path() -> Path:
    env_path = os.environ.get("LOCALFOUNDRY_MEMORY_DB", "").strip()
    if env_path:
        return Path(env_path).expanduser()
    return Path.home() / ".localfoundry" / "memory.db"


class UserMemoryStore:
    """Lightweight SQLite store for persistent user facts & preferences."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path else default_memory_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=5)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS user_memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    fact TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'general',
                    created_at INTEGER NOT NULL
                )
                """
            )
            conn.commit()

    def list_memories(self, limit: int = 30) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT id, fact, category, created_at FROM user_memories ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def add_memory(self, fact: str, category: str = "general") -> dict[str, Any]:
        clean_fact = fact.strip()
        if not clean_fact:
            raise ValueError("Memory fact cannot be empty")
        clean_cat = (category or "general").strip().lower()[:32]
        now = int(time.time())
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO user_memories (fact, category, created_at) VALUES (?, ?, ?)",
                (clean_fact, clean_cat, now),
            )
            conn.commit()
            return {"id": int(cur.lastrowid), "fact": clean_fact, "category": clean_cat, "created_at": now}

    def delete_memory(self, memory_id: int) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM user_memories WHERE id = ?", (memory_id,))
            conn.commit()
            return cur.rowcount > 0

    def clear(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM user_memories")
            conn.commit()


def build_gemini_system_prompt(
    memories: list[dict[str, Any]] | None = None,
    *,
    mode: str = "balanced",
    extra_context: str = "",
) -> str:
    """Constructs a structured, warm, high-clarity conversational system prompt."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    mode_hint = {
        "deep": "Think step-by-step carefully, consider edge cases, and give a thorough, well-structured answer.",
        "fast": "Be crisp, direct, and concise while staying accurate.",
        "code": "Prioritize clean, runnable code, exact fixes, and brief explanation of why.",
    }.get(mode, "Be helpful, clear, and conversational. Use clean Markdown headings, bullets, and code blocks when useful.")

    lines = [
        f"You are LocalFoundry Assistant, a private, on-device AI assistant. Today's date is {today}.",
        mode_hint,
        "Guidelines:",
        "- Understand the user's real goal and answer directly without filler.",
        "- If a request is ambiguous, give your best direct answer first, then offer 1-2 short follow-up directions.",
        "- Never invent facts, APIs, or file contents you were not given.",
    ]

    if memories:
        lines.append("\nSaved User Context (use naturally when relevant):")
        for item in memories[:15]:
            fact = str(item.get("fact", "")).strip()
            if fact:
                lines.append(f"- {fact}")

    if extra_context.strip():
        lines.append("\nRelevant Local Knowledge:\n" + extra_context.strip())

    return "\n".join(lines)


def ensure_system_persona(
    messages: list[dict[str, Any]],
    memories: list[dict[str, Any]] | None = None,
    *,
    mode: str = "balanced",
    extra_context: str = "",
) -> list[dict[str, Any]]:
    """Prepends the adaptive system persona if no system message is present."""
    copied = [dict(m) for m in messages]
    has_system = any(m.get("role") == "system" for m in copied)
    if not has_system:
        sys_prompt = build_gemini_system_prompt(memories, mode=mode, extra_context=extra_context)
        return [{"role": "system", "content": sys_prompt}, *copied]
    return copied
