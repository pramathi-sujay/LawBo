"""Saved chats in PostgreSQL. Every query checks the owner, so nobody can open another's chat."""

from uuid import UUID

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from app.config import settings

TABLES = """
CREATE TABLE IF NOT EXISTS chats (
    id         UUID PRIMARY KEY,
    owner_id   UUID NOT NULL,
    title      TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS chats_by_owner ON chats (owner_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS messages (
    id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    chat_id UUID NOT NULL REFERENCES chats (id) ON DELETE CASCADE,
    role    TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    details JSONB NOT NULL DEFAULT '{}'  -- sources, notes, cited, status
);
CREATE INDEX IF NOT EXISTS messages_by_chat ON messages (chat_id, id);
"""


class Database:
    def __init__(self, url: str = "") -> None:
        self.pool = ConnectionPool(
            url or settings.database_url,
            kwargs={"row_factory": dict_row},
            min_size=1,
            max_size=5,
            check=ConnectionPool.check_connection,  # free databases drop idle connections
            open=False,
        )

    def open(self) -> None:
        self.pool.open(wait=True, timeout=15)
        with self.pool.connection() as db:
            db.execute(TABLES)

    def close(self) -> None:
        self.pool.close()

    def list_chats(self, owner: UUID) -> list[dict]:
        with self.pool.connection() as db:
            return db.execute(
                "SELECT id, title FROM chats WHERE owner_id = %s"
                " ORDER BY updated_at DESC LIMIT 100",
                (owner,),
            ).fetchall()

    def chat_owner(self, chat_id: UUID) -> UUID | None:
        with self.pool.connection() as db:
            row = db.execute("SELECT owner_id FROM chats WHERE id = %s", (chat_id,)).fetchone()
        return row["owner_id"] if row else None

    def get_messages(self, chat_id: UUID, owner: UUID) -> list[dict]:
        with self.pool.connection() as db:
            rows = db.execute(
                "SELECT role, content, details FROM messages JOIN chats ON chats.id = chat_id"
                " WHERE chat_id = %s AND owner_id = %s ORDER BY messages.id",
                (chat_id, owner),
            ).fetchall()
        return [{"role": r["role"], "content": r["content"], **r["details"]} for r in rows]

    def save_turn(
        self, chat_id: UUID, owner: UUID, question: str, answer: str, details: dict
    ) -> None:
        """Save question and answer together, so a lost connection never leaves half a turn."""
        with self.pool.connection() as db:
            db.execute(
                "INSERT INTO chats (id, owner_id, title) VALUES (%s, %s, %s)"
                " ON CONFLICT (id) DO UPDATE SET updated_at = now()",
                (chat_id, owner, question[:80]),
            )
            db.execute(
                "INSERT INTO messages (chat_id, role, content, details)"
                " VALUES (%s, 'user', %s, '{}'), (%s, 'assistant', %s, %s)",
                (chat_id, question, chat_id, answer, Jsonb(details)),
            )

    def delete_chat(self, chat_id: UUID, owner: UUID) -> None:
        with self.pool.connection() as db:
            db.execute("DELETE FROM chats WHERE id = %s AND owner_id = %s", (chat_id, owner))
