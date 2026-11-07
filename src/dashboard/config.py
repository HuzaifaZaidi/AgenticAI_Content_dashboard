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
    app_env: str = "development"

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


def _read_secrets() -> dict[str, object]:
    """Read Streamlit Cloud secrets when the app runs there.

    Accessing ``st.secrets`` outside a Streamlit runtime (tests, the MCP
    server) raises or returns nothing; an empty mapping is the safe fallback.
    """
    try:
        import streamlit as st

        return dict(st.secrets)
    except Exception:
        return {}


def _value(name: str, secrets: dict[str, object]) -> str:
    """Environment first, then Streamlit secrets, then an empty string."""
    value = os.getenv(name)
    if value:
        return value
    secret = secrets.get(name)
    return str(secret) if secret else ""


def load_settings() -> Settings:
    """Load settings from the environment, then Streamlit secrets.

    A local ``.env`` is loaded into the environment first, so its values win.
    On Streamlit Community Cloud there is no ``.env``; the secrets set in the
    app dashboard are used instead.
    """
    load_dotenv()
    secrets = _read_secrets()
    return Settings(
        deepseek_api_key=_value("DEEPSEEK_API_KEY", secrets) or None,
        deepseek_base_url=(
            _value("DEEPSEEK_BASE_URL", secrets) or DEFAULT_BASE_URL
        ),
        deepseek_model=_value("DEEPSEEK_MODEL", secrets) or DEFAULT_MODEL,
        sqlite_path=_value("APP_DB_PATH", secrets) or DEFAULT_DB_PATH,
        ai_timeout_seconds=_timeout_from_env(),
        metabase_url=_value("METABASE_URL", secrets) or None,
        metabase_api_key=_value("METABASE_API_KEY", secrets) or None,
        html_cdn_base_url=_value("HTML_CDN_BASE_URL", secrets),
        app_env=_value("APP_ENV", secrets) or "development",
    )
