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


def test_settings_reads_metabase(monkeypatch):
    monkeypatch.setattr("dashboard.config.load_dotenv", lambda: None)
    monkeypatch.setenv("METABASE_URL", "https://example.test")
    monkeypatch.setenv("METABASE_API_KEY", "secret-value")
    monkeypatch.setenv("HTML_CDN_BASE_URL", "https://cdn.example.test/html")

    settings = load_settings()

    assert settings.has_metabase is True
    assert settings.metabase_url == "https://example.test"
    assert settings.html_cdn_base_url == "https://cdn.example.test/html"
    assert "secret-value" not in repr(settings)


def test_missing_metabase_is_not_configured(monkeypatch):
    monkeypatch.setattr("dashboard.config.load_dotenv", lambda: None)
    monkeypatch.delenv("METABASE_URL", raising=False)
    monkeypatch.delenv("METABASE_API_KEY", raising=False)

    settings = load_settings()

    assert settings.has_metabase is False
