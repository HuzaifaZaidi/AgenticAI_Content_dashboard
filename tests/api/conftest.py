import pytest

from dashboard.config import Settings


@pytest.fixture
def settings(tmp_path) -> Settings:
    """Settings with no Metabase credentials and a throwaway database."""
    return Settings(sqlite_path=str(tmp_path / "app.sqlite3"))
