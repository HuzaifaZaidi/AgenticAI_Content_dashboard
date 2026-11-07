from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


@pytest.fixture(autouse=True)
def settings_env(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_MODEL", "deepseek-flash")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-old-test")
    monkeypatch.setenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    # Keep the tests off the developer's real .env.
    monkeypatch.setattr("dashboard.config.load_dotenv", lambda *args, **kwargs: None)


def make_app(tmp_path: Path, env_text: str):
    env = tmp_path / ".env"
    env.write_text(env_text, encoding="utf-8")

    def app_fn(dotenv_path):
        from dashboard.ui.settings import render_settings

        render_settings(dotenv_path=dotenv_path)

    app = AppTest.from_function(
        app_fn, default_timeout=15, args=(str(env),)
    ).run()
    return env, app


def test_settings_page_shows_configuration_status(tmp_path):
    _, app = make_app(
        tmp_path,
        'DEEPSEEK_MODEL="deepseek-flash"\nDEEPSEEK_API_KEY="sk-old-test"\n',
    )

    assert not app.exception
    assert any("Status: Configured" in item.value for item in app.caption)
    assert app.text_input(key="settings_model").value == "deepseek-flash"
    assert app.text_input(key="settings_api_key").value == ""


def test_save_writes_model_and_key(tmp_path):
    env, app = make_app(
        tmp_path,
        'DEEPSEEK_MODEL="old-model"\n'
        'DEEPSEEK_API_KEY="sk-old-test"\n'
        "KEEP_ME=yes\n",
    )

    app.text_input(key="settings_model").set_value("deepseek-chat")
    app.text_input(key="settings_api_key").set_value("sk-new-test")
    app.button(key="settings_save").click().run()

    assert not app.exception
    text = env.read_text(encoding="utf-8")
    assert "deepseek-chat" in text
    assert "sk-new-test" in text
    assert "KEEP_ME=yes" in text
    assert any("Settings saved" in item.value for item in app.success)


def test_blank_key_keeps_the_existing_key(tmp_path):
    env, app = make_app(
        tmp_path,
        'DEEPSEEK_MODEL="old-model"\nDEEPSEEK_API_KEY="sk-old-test"\n',
    )

    app.text_input(key="settings_model").set_value("deepseek-flash")
    app.button(key="settings_save").click().run()

    assert not app.exception
    text = env.read_text(encoding="utf-8")
    assert "sk-old-test" in text
    assert "deepseek-flash" in text


def test_clear_key_removes_it(tmp_path):
    env, app = make_app(
        tmp_path,
        'DEEPSEEK_MODEL="old-model"\nDEEPSEEK_API_KEY="sk-old-test"\n',
    )

    app.checkbox(key="settings_clear_key").set_value(True)
    app.button(key="settings_save").click().run()

    assert not app.exception
    text = env.read_text(encoding="utf-8")
    assert "DEEPSEEK_API_KEY" not in text
    assert any("Status: Not configured" in item.value for item in app.caption)


def test_production_mode_hides_the_form(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")

    _, app = make_app(
        tmp_path,
        'DEEPSEEK_MODEL="deepseek-flash"\nDEEPSEEK_API_KEY="sk-old-test"\n',
    )

    assert not app.exception
    assert "settings_model" not in [widget.key for widget in app.text_input]
    assert any(
        "Editing is disabled in production" in item.value
        for item in app.info
    )


def test_rejects_a_new_key_and_clear_together(tmp_path):
    env, app = make_app(
        tmp_path,
        'DEEPSEEK_MODEL="old-model"\nDEEPSEEK_API_KEY="sk-old-test"\n',
    )

    app.checkbox(key="settings_clear_key").set_value(True)
    app.text_input(key="settings_api_key").set_value("sk-new-test")
    app.button(key="settings_save").click().run()

    assert any("either a new key or removal" in item.value for item in app.error)
    text = env.read_text(encoding="utf-8")
    assert "sk-old-test" in text
