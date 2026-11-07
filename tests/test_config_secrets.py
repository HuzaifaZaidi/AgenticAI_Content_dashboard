import pytest

from dashboard import config

ENV_NAMES = (
    "DEEPSEEK_API_KEY",
    "DEEPSEEK_BASE_URL",
    "DEEPSEEK_MODEL",
    "APP_DB_PATH",
    "AI_TIMEOUT_SECONDS",
    "METABASE_URL",
    "METABASE_API_KEY",
    "HTML_CDN_BASE_URL",
    "APP_ENV",
)


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)
    # Do not read the developer's real .env while testing precedence.
    monkeypatch.setattr(config, "load_dotenv", lambda *args, **kwargs: None)
    monkeypatch.setattr(config, "_read_secrets", lambda: {}, raising=False)


def test_secrets_are_used_when_environment_is_absent(monkeypatch):
    monkeypatch.setattr(
        config,
        "_read_secrets",
        lambda: {
            "DEEPSEEK_API_KEY": "sk-secret-test",
            "DEEPSEEK_MODEL": "deepseek-chat",
            "DEEPSEEK_BASE_URL": "https://secrets.example.test",
            "METABASE_URL": "https://metabase.example.test",
            "METABASE_API_KEY": "mb-secret-test",
            "HTML_CDN_BASE_URL": "https://cdn.example.test",
            "APP_ENV": "production",
        },
    )

    settings = config.load_settings()

    assert settings.deepseek_api_key == "sk-secret-test"
    assert settings.deepseek_model == "deepseek-chat"
    assert settings.deepseek_base_url == "https://secrets.example.test"
    assert settings.metabase_url == "https://metabase.example.test"
    assert settings.metabase_api_key == "mb-secret-test"
    assert settings.html_cdn_base_url == "https://cdn.example.test"
    assert settings.app_env == "production"
    assert settings.has_api_key is True
    assert settings.has_metabase is True


def test_environment_wins_over_secrets(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_MODEL", "env-model")
    monkeypatch.setattr(
        config,
        "_read_secrets",
        lambda: {"DEEPSEEK_MODEL": "secret-model"},
    )

    assert config.load_settings().deepseek_model == "env-model"


def test_defaults_when_neither_source_is_set():
    settings = config.load_settings()

    assert settings.deepseek_api_key is None
    assert settings.has_api_key is False
    assert settings.deepseek_model == config.DEFAULT_MODEL
    assert settings.deepseek_base_url == config.DEFAULT_BASE_URL
    assert settings.app_env == "development"
