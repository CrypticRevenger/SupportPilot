"""SQLite persistence: documents, chunks, conversations, messages, leads, tickets."""
from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

from .config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, source_type TEXT NOT NULL,
    chunk_count INTEGER NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT, doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    text TEXT NOT NULL, page INTEGER, embedding BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY, created_at TEXT NOT NULL, page_url TEXT, status TEXT NOT NULL DEFAULT 'open'
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL, content TEXT NOT NULL, sources TEXT, confidence REAL, action TEXT,
    latency_ms INTEGER, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS leads (
    id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id TEXT, name TEXT, email TEXT, phone TEXT,
    interest TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id TEXT, summary TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'normal', status TEXT NOT NULL DEFAULT 'open', created_at TEXT NOT NULL
);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(settings.db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def tx():
    conn = connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with tx() as c:
        c.executescript(SCHEMA)


def rows(sql: str, args: tuple = ()) -> list[dict]:
    with tx() as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]


# ---- conversations & messages ----
def ensure_conversation(conv_id: str | None, page_url: str | None = None) -> str:
    with tx() as c:
        if conv_id and c.execute("SELECT 1 FROM conversations WHERE id=?", (conv_id,)).fetchone():
            return conv_id
        conv_id = conv_id or uuid.uuid4().hex[:12]
        c.execute("INSERT INTO conversations (id, created_at, page_url) VALUES (?,?,?)", (conv_id, now(), page_url))
        return conv_id


def add_message(conv_id: str, role: str, content: str, sources=None, confidence=None, action=None, latency_ms=None):
    with tx() as c:
        c.execute(
            "INSERT INTO messages (conversation_id, role, content, sources, confidence, action, latency_ms, created_at)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (conv_id, role, content, json.dumps(sources) if sources else None, confidence, action, latency_ms, now()),
        )


def history(conv_id: str, limit: int = 8) -> list[dict]:
    r = rows(
        "SELECT role, content FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT ?", (conv_id, limit)
    )
    return list(reversed(r))


def add_lead(conv_id: str, lead: dict) -> int:
    with tx() as c:
        cur = c.execute(
            "INSERT INTO leads (conversation_id, name, email, phone, interest, created_at) VALUES (?,?,?,?,?,?)",
            (conv_id, lead.get("name"), lead.get("email"), lead.get("phone"), lead.get("interest"), now()),
        )
        return cur.lastrowid


def add_ticket(conv_id: str, summary: str, priority: str) -> int:
    with tx() as c:
        cur = c.execute(
            "INSERT INTO tickets (conversation_id, summary, priority, created_at) VALUES (?,?,?,?)",
            (conv_id, summary, priority, now()),
        )
        c.execute("UPDATE conversations SET status='escalated' WHERE id=?", (conv_id,))
        return cur.lastrowid
