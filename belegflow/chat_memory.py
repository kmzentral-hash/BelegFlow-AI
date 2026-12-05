import json
import uuid

from .database import connection

SCHEMA = """
CREATE TABLE IF NOT EXISTS chat_sessions (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    sources_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(session_id)
        REFERENCES chat_sessions(id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_chat_messages_session
ON chat_messages(session_id, id);
"""


def initialize_memory(db_path, password):
    with connection(db_path, password) as con:
        con.executescript(SCHEMA)


def create_session(db_path, password, title="Neuer Chat"):
    initialize_memory(db_path, password)

    title = title.strip()[:120] or "Neuer Chat"
    session_id = str(uuid.uuid4())

    with connection(db_path, password) as con:
        con.execute(
            "INSERT INTO chat_sessions (id, title) VALUES (?, ?)",
            (session_id, title),
        )

    return {"id": session_id, "title": title}


def list_sessions(db_path, password):
    initialize_memory(db_path, password)

    with connection(db_path, password) as con:
        rows = con.execute(
            """
            SELECT id, title, created_at, updated_at
            FROM chat_sessions
            ORDER BY updated_at DESC, id
            LIMIT 200
            """
        ).fetchall()

    keys = ("id", "title", "created_at", "updated_at")
    return [dict(zip(keys, row, strict=True)) for row in rows]


def save_turn(
    db_path,
    password,
    session_id,
    question,
    answer,
    sources=None,
):
    if not question.strip() or len(question) > 4000:
        raise ValueError("Invalid question")

    if not answer.strip() or len(answer) > 32000:
        raise ValueError("Invalid answer")

    sources_json = json.dumps(
        sources or [],
        ensure_ascii=False,
        allow_nan=False,
    )

    if len(sources_json) > 100000:
        raise ValueError("Sources exceed storage limit")

    with connection(db_path, password) as con:
        con.execute("BEGIN IMMEDIATE")

        exists = con.execute(
            "SELECT id FROM chat_sessions WHERE id = ?",
            (session_id,),
        ).fetchone()

        if not exists:
            raise KeyError("Chat session not found")

        con.executemany(
            """
            INSERT INTO chat_messages (
                session_id, role, content, sources_json
            )
            VALUES (?, ?, ?, ?)
            """,
            [
                (session_id, "user", question, "[]"),
                (session_id, "assistant", answer, sources_json),
            ],
        )

        con.execute(
            """
            UPDATE chat_sessions
            SET updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (session_id,),
        )


def get_history(
    db_path,
    password,
    session_id,
    limit=20,
):
    if not 1 <= limit <= 200:
        raise ValueError("Invalid history limit")

    initialize_memory(db_path, password)

    with connection(db_path, password) as con:
        exists = con.execute(
            "SELECT id FROM chat_sessions WHERE id = ?",
            (session_id,),
        ).fetchone()

        if not exists:
            raise KeyError("Chat session not found")

        rows = con.execute(
            """
            SELECT role, content, sources_json, created_at
            FROM chat_messages
            WHERE session_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (session_id, limit),
        ).fetchall()

    return [
        {
            "role": role,
            "content": content,
            "sources": json.loads(sources),
            "created_at": timestamp,
        }
        for role, content, sources, timestamp in reversed(rows)
    ]


def build_context(
    db_path,
    password,
    session_id,
    max_chars=6000,
):
    if not 1 <= max_chars <= 12000:
        raise ValueError("Invalid context limit")

    history = get_history(db_path, password, session_id, limit=12)

    result = []
    remaining = max_chars

    for message in reversed(history):
        content = message["content"]

        if len(content) > remaining:
            break

        result.append(
            {
                "role": message["role"],
                "content": content,
            }
        )

        remaining -= len(content)

    return list(reversed(result))


def delete_session(db_path, password, session_id):
    initialize_memory(db_path, password)

    with connection(db_path, password) as con:
        result = con.execute(
            "DELETE FROM chat_sessions WHERE id = ?",
            (session_id,),
        )

        if result.rowcount != 1:
            raise KeyError("Chat session not found")

    return {"status": "deleted"}
