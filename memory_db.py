from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import uuid

DB_PATH = Path(__file__).resolve().parent / "mailbox" / "midna_memory.db"


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def init_db() -> None:
    """Create threads and messages tables if they don't exist."""
    with _connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS threads (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                mode TEXT NOT NULL DEFAULT 'General',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                thread_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                model TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (thread_id) REFERENCES threads(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_messages_thread
                ON messages(thread_id, id);
            """
        )


def create_thread(title: str = "New Chat", mode: str = "General") -> str:
    thread_id = uuid.uuid4().hex[:12]
    now = _now()
    with _connect() as conn:
        conn.execute(
            "INSERT INTO threads (id, title, mode, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (thread_id, title, mode, now, now),
        )
    return thread_id


def list_threads(limit: int = 30) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT id, title, mode, created_at, updated_at
            FROM threads
            ORDER BY updated_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_messages(thread_id: str) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT role, content, model, created_at
            FROM messages
            WHERE thread_id = ?
            ORDER BY id ASC
            """,
            (thread_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def add_message(thread_id: str, role: str, content: str, model: str = "") -> None:
    now = _now()
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO messages (thread_id, role, content, model, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (thread_id, role, content, model, now),
        )
        # Auto-title new threads from the first user prompt
        if role == "user":
            row = conn.execute(
                "SELECT title FROM threads WHERE id = ?", (thread_id,)
            ).fetchone()
            if row and row["title"] == "New Chat":
                clean_title = " ".join(content.strip().split())[:45]
                if len(content.strip()) > 45:
                    clean_title += "..."
                conn.execute(
                    "UPDATE threads SET title = ?, updated_at = ? WHERE id = ?",
                    (clean_title or "New Chat", now, thread_id),
                )
                return

        conn.execute(
            "UPDATE threads SET updated_at = ? WHERE id = ?",
            (now, thread_id),
        )


def delete_thread(thread_id: str) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM threads WHERE id = ?", (thread_id,))


def clear_thread_messages(thread_id: str) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM messages WHERE thread_id = ?", (thread_id,))
        conn.execute(
            "UPDATE threads SET title = 'New Chat', updated_at = ? WHERE id = ?",
            (_now(), thread_id),
        )
        