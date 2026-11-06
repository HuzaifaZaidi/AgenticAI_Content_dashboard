"""Application configuration.

All configuration comes from environment variables, optionally loaded from a
gitignored .env file. Secrets are never printed: the API key field is excluded
from the dataclass repr.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

DEFAULT_MODEL = "deepseek-flash"
DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_DB_PATH = "data/app.sqlite3"
DEFAULT_TIMEOUT_SECONDS = 60.0


@dataclass(frozen=True)
class Settings:
    deepseek_api_key: str | None = field(default=None, repr=False)
    deepseek_base_url: str = DEFAULT_BASE_URL
    deepseek_model: str = DEFAULT_MODEL
    sqlite_path: str = DEFAULT_DB_PATH
    ai_timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
    metabase_url: str | None = None
    metabase_api_key: str | None = field(default=None, repr=False)
    html_cdn_base_url: str = ""

    @property
    def has_api_key(self) -> bool:
        return bool(self.deepseek_api_key)

    @property
    def has_metabase(self) -> bool:
        return bool(self.metabase_url and self.metabase_api_key)


def _timeout_from_env() -> float:
    raw = os.getenv("AI_TIMEOUT_SECONDS", "").strip()
    if not raw:
        return DEFAULT_TIMEOUT_SECONDS
    try:
        value = float(raw)
    except ValueError:
        return DEFAULT_TIMEOUT_SECONDS
    return value if value > 0 else DEFAULT_TIMEOUT_SECONDS


def load_settings() -> Settings:
    """Load settings from the environment, then .env if present."""
    load_dotenv()
    return Settings(
        deepseek_api_key=os.getenv("DEEPSEEK_API_KEY") or None,
        deepseek_base_url=os.getenv("DEEPSEEK_BASE_URL") or DEFAULT_BASE_URL,
        deepseek_model=os.getenv("DEEPSEEK_MODEL") or DEFAULT_MODEL,
        sqlite_path=os.getenv("APP_DB_PATH") or DEFAULT_DB_PATH,
        ai_timeout_seconds=_timeout_from_env(),
        metabase_url=os.getenv("METABASE_URL") or None,
        metabase_api_key=os.getenv("METABASE_API_KEY") or None,
        html_cdn_base_url=os.getenv("HTML_CDN_BASE_URL") or "",
    )
