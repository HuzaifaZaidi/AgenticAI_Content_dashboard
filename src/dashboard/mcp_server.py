"""Read-only MCP server for the app's SQLite database.

Exposes exactly one tool. The database is opened with `mode=ro`, and every
statement is checked before it reaches SQLite: one SELECT, no write or DDL
keywords. This is a development tool, not part of the Streamlit app.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
from pathlib import Path

from mcp.server.mcpserver import MCPServer

MAX_ROWS = 100
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "app.sqlite3"

FORBIDDEN = re.compile(
    r"\b(insert|update|delete|alter|drop|truncate|create|attach|detach|"
    r"pragma|vacuum|replace|reindex)\b",
    re.IGNORECASE,
)


class UnsafeQuery(ValueError):
    """The statement is not a single read-only SELECT."""


def validate_sql(sql: str) -> str:
    statement = sql.strip()
    if not statement:
        raise UnsafeQuery("empty query")
    if statement.endswith(";"):
        statement = statement[:-1].rstrip()
    if ";" in statement:
        raise UnsafeQuery("only one statement is allowed")
    if not re.match(r"^select\b", statement, re.IGNORECASE):
        raise UnsafeQuery("only SELECT statements are allowed")
    if FORBIDDEN.search(statement):
        raise UnsafeQuery("write or DDL keywords are not allowed")
    return statement


def run_query(sql: str, db_path: str | Path, max_rows: int = MAX_ROWS) -> dict:
    statement = validate_sql(sql)
    path = Path(db_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"database not found: {path}")

    connection = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    try:
        connection.row_factory = sqlite3.Row
        cursor = connection.execute(statement)
        rows = cursor.fetchmany(max_rows + 1)
        columns = [item[0] for item in (cursor.description or [])]
        return {
            "columns": columns,
            "rows": [dict(row) for row in rows[:max_rows]],
            "truncated": len(rows) > max_rows,
        }
    finally:
        connection.close()


server = MCPServer(
    "app-db-readonly",
    instructions=(
        "Read-only access to the dashboard's SQLite database. "
        "One SELECT per call. Writes and DDL are rejected."
    ),
)


@server.tool(
    description=(
        "Run one read-only SELECT against the dashboard database. "
        "Useful for inspecting generation history and token usage. "
        "Any write, DDL, or multiple statements are rejected."
    )
)
def query_app_db(sql: str) -> str:
    db_path = os.environ.get("APP_DB_PATH") or DEFAULT_DB_PATH
    try:
        return json.dumps(run_query(sql, db_path), default=str)
    except Exception as exc:
        return json.dumps({"error": f"{type(exc).__name__}: {exc}"})


def main() -> None:
    server.run("stdio")


if __name__ == "__main__":
    main()
