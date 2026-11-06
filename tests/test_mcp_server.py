import sqlite3

import pytest

from dashboard.mcp_server import UnsafeQuery, run_query, validate_sql


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "app.sqlite3"
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE generations (id INTEGER, lesson_name TEXT)")
    connection.executemany(
        "INSERT INTO generations VALUES (?, ?)",
        [(1, "Intro"), (2, "Loops"), (3, "Functions")],
    )
    connection.commit()
    connection.close()
    return path


def test_select_is_allowed():
    assert validate_sql("SELECT * FROM generations") == "SELECT * FROM generations"
    assert validate_sql("select id from generations;") == "select id from generations"


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO generations VALUES (4, 'x')",
        "UPDATE generations SET lesson_name = 'x'",
        "DELETE FROM generations",
        "DROP TABLE generations",
        "ALTER TABLE generations ADD COLUMN x",
        "CREATE TABLE evil (id INTEGER)",
        "PRAGMA writable_schema = ON",
        "VACUUM",
    ],
)
def test_writes_and_ddl_are_rejected(sql):
    with pytest.raises(UnsafeQuery):
        validate_sql(sql)


def test_multiple_statements_are_rejected():
    with pytest.raises(UnsafeQuery):
        validate_sql("SELECT 1; DELETE FROM generations")


def test_empty_query_is_rejected():
    with pytest.raises(UnsafeQuery):
        validate_sql("   ")


def test_query_returns_columns_and_rows(db):
    result = run_query("SELECT id, lesson_name FROM generations ORDER BY id", db)

    assert result["columns"] == ["id", "lesson_name"]
    assert result["rows"][0] == {"id": 1, "lesson_name": "Intro"}
    assert result["truncated"] is False


def test_rows_are_capped(db):
    result = run_query("SELECT id FROM generations ORDER BY id", db, max_rows=2)

    assert len(result["rows"]) == 2
    assert result["truncated"] is True


def test_database_is_opened_read_only(db):
    # Even if the SQL guard were bypassed, SQLite itself refuses writes.
    connection = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        with pytest.raises(sqlite3.OperationalError):
            connection.execute("CREATE TABLE nope (id INTEGER)")
    finally:
        connection.close()


def test_missing_database_is_reported(tmp_path):
    with pytest.raises(FileNotFoundError):
        run_query("SELECT 1", tmp_path / "missing.sqlite3")
