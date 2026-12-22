"""Conversation memory stored in SQLite."""
import json
import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from app.logging_setup import get_logger

logger = get_logger("database")

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL REFERENCES sessions (session_id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    created_at TEXT NOT NULL,
    metadata TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages (session_id, id);
"""

SESSION_QUERY = """
SELECT s.session_id, s.created_at, s.updated_at, COUNT(m.id) AS message_count
FROM sessions s LEFT JOIN messages m USING (session_id)
"""


class SessionNotFound(LookupError):
    pass


class ConversationStore:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.executescript(SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        # one short lived connection per operation keeps this safe across threads
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def create_session(self) -> dict:
        session_id, now = str(uuid.uuid4()), _now()
        with self._connect() as connection:
            connection.execute("INSERT INTO sessions VALUES (?, ?, ?)", (session_id, now, now))
        logger.info("created session %s", session_id)
        return self.get_session(session_id)

    def get_session(self, session_id: str) -> dict:
        with self._connect() as connection:
            row = connection.execute(
                f"{SESSION_QUERY} WHERE s.session_id = ? GROUP BY s.session_id", (session_id,)
            ).fetchone()
        if row is None:
            raise SessionNotFound(f"Session not found: {session_id}")
        return dict(row)

    def list_sessions(self) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                f"{SESSION_QUERY} GROUP BY s.session_id ORDER BY s.updated_at DESC"
            ).fetchall()
        return [dict(row) for row in rows]

    def delete_session(self, session_id: str) -> None:
        self.get_session(session_id)
        with self._connect() as connection:
            connection.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))
        logger.info("deleted session %s", session_id)

    def add_exchange(self, session_id: str, question: str, answer: str, metadata: dict) -> None:
        """Store a question with its answer, both or neither."""
        self.get_session(session_id)
        now = _now()
        insert = (
            "INSERT INTO messages (session_id, role, content, created_at, metadata) "
            "VALUES (?, ?, ?, ?, ?)"
        )
        with self._connect() as connection:
            connection.execute(insert, (session_id, "user", question, now, "{}"))
            connection.execute(
                insert,
                (session_id, "assistant", answer, now, json.dumps(metadata, ensure_ascii=False)),
            )
            connection.execute(
                "UPDATE sessions SET updated_at = ? WHERE session_id = ?", (now, session_id)
            )

    def get_messages(self, session_id: str, limit: int | None = None) -> list[dict]:
        """Messages in order. With a limit, only the most recent ones."""
        self.get_session(session_id)
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT role, content, created_at, metadata FROM messages "
                "WHERE session_id = ? ORDER BY id DESC LIMIT ?",
                (session_id, -1 if limit is None else limit),
            ).fetchall()
        return [{**dict(row), "metadata": json.loads(row["metadata"])} for row in reversed(rows)]

    def stats(self) -> dict:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT (SELECT COUNT(*) FROM sessions) AS total_sessions, "
                "(SELECT COUNT(*) FROM messages) AS total_messages"
            ).fetchone()
        return dict(row)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
