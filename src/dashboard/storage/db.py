"""App-owned SQLite storage.

Never the source database. Holds generated artifacts and token usage so work
survives a restart.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS generations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lesson_id INTEGER NOT NULL,
    lesson_name TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('lesson', 'quiz')),
    prompt_version TEXT NOT NULL,
    model TEXT NOT NULL,
    source_kind TEXT,
    tokens_in INTEGER,
    tokens_out INTEGER,
    output_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class GenerationStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection, connection:
            connection.executescript(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    def save_generation(
        self,
        *,
        lesson_id: int,
        lesson_name: str,
        kind: str,
        prompt_version: str,
        model: str,
        source_kind: str | None,
        tokens_in: int | None,
        tokens_out: int | None,
        output_json: str,
    ) -> int:
        with closing(self._connect()) as connection, connection:
            cursor = connection.execute(
                """
                INSERT INTO generations (
                    lesson_id, lesson_name, kind, prompt_version, model,
                    source_kind, tokens_in, tokens_out, output_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    lesson_id,
                    lesson_name,
                    kind,
                    prompt_version,
                    model,
                    source_kind,
                    tokens_in,
                    tokens_out,
                    output_json,
                    _now(),
                ),
            )
            return int(cursor.lastrowid)

    def get_generation(self, generation_id: int) -> dict | None:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT * FROM generations WHERE id = ?", (generation_id,)
            ).fetchone()
        return dict(row) if row else None

    def list_recent(self, limit: int = 100) -> list[dict]:
        with closing(self._connect()) as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM generations
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]
