"""Persist the editable DeepSeek settings in the local .env file.

Only the model name and API key are editable here. The key is written to a
gitignored file, never rendered, and never logged. The rest of the .env file
is preserved.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from dotenv import find_dotenv, set_key, unset_key

MODEL_ENV = "DEEPSEEK_MODEL"
API_KEY_ENV = "DEEPSEEK_API_KEY"

_MODEL_PATTERN = re.compile(r"[A-Za-z0-9._:/@-]+")


def resolve_dotenv_path(dotenv_path: str | Path | None = None) -> Path:
    """Return the .env path the app reads, or a cwd fallback."""
    if dotenv_path is not None:
        return Path(dotenv_path)
    found = find_dotenv(usecwd=True)
    return Path(found) if found else Path.cwd() / ".env"


def save_deepseek_settings(
    *,
    model: str,
    api_key: str | None = None,
    clear_api_key: bool = False,
    dotenv_path: str | Path | None = None,
) -> Path:
    """Save the model and, when supplied, the API key.

    - An empty or whitespace-only ``api_key`` keeps the existing key.
    - ``clear_api_key=True`` removes it, even if a key was also supplied.
    - The current process environment is updated so the next provider build
      sees the new values without restarting Streamlit.
    """
    model = (model or "").strip()
    if not _MODEL_PATTERN.fullmatch(model):
        raise ValueError(
            "Model must be a non-empty name without spaces or line breaks."
        )

    key = (api_key or "").strip()
    if "\n" in key or "\r" in key:
        raise ValueError("API key must not contain line breaks.")
    if key and any(character.isspace() for character in key):
        raise ValueError("API key must not contain spaces.")

    path = resolve_dotenv_path(dotenv_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(exist_ok=True)

    set_key(str(path), MODEL_ENV, model, quote_mode="always")
    os.environ[MODEL_ENV] = model

    if clear_api_key:
        unset_key(str(path), API_KEY_ENV)
        os.environ.pop(API_KEY_ENV, None)
    elif key:
        set_key(str(path), API_KEY_ENV, key, quote_mode="always")
        os.environ[API_KEY_ENV] = key

    return path
