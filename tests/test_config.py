from dashboard.config import (
    DEFAULT_BASE_URL,
    DEFAULT_DB_PATH,
    DEFAULT_MODEL,
    DEFAULT_TIMEOUT_SECONDS,
    load_settings,
)

ENV_KEYS = [
    "DEEPSEEK_API_KEY",
    "DEEPSEEK_BASE_URL",
    "DEEPSEEK_MODEL",
    "APP_DB_PATH",
    "AI_TIMEOUT_SECONDS",
]


def _clear_env(monkeypatch):
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def test_defaults_when_env_is_empty(monkeypatch):
    _clear_env(monkeypatch)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "")

    settings = load_settings()

    # Assert the boolean, never the secret value: a failing assertion on
    # the value itself would print the key into test output.
    assert settings.has_api_key is False
    assert settings.deepseek_base_url == DEFAULT_BASE_URL
    assert settings.deepseek_model == DEFAULT_MODEL
    assert settings.sqlite_path == DEFAULT_DB_PATH
    assert settings.ai_timeout_seconds == DEFAULT_TIMEOUT_SECONDS


def test_api_key_is_never_in_repr(monkeypatch):
    _clear_env(monkeypatch)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-secret-value")

    settings = load_settings()

    assert settings.has_api_key is True
    assert "sk-secret-value" not in repr(settings)


def test_invalid_timeout_falls_back(monkeypatch, tmp_path):
    _clear_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("AI_TIMEOUT_SECONDS", "not-a-number")

    assert load_settings().ai_timeout_seconds == DEFAULT_TIMEOUT_SECONDS


def test_valid_timeout_is_parsed(monkeypatch, tmp_path):
    _clear_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("AI_TIMEOUT_SECONDS", "12.5")

    assert load_settings().ai_timeout_seconds == 12.5
