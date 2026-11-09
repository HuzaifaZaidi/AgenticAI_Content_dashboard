import pytest
from streamlit.testing.v1 import AppTest


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_MODEL", "deepseek-flash")
    # Keep the tests off the developer's real .env and secrets.
    monkeypatch.setattr(
        "dashboard.config.load_dotenv", lambda *args, **kwargs: None
    )
    monkeypatch.setattr("dashboard.config._read_secrets", lambda: {})


def make_app():
    def app_fn():
        from dashboard.ui.settings import render_settings

        render_settings()

    return AppTest.from_function(app_fn, default_timeout=15).run()


def test_settings_page_starts_unconfigured():
    app = make_app()

    assert not app.exception
    assert any("Status: Not configured" in item.value for item in app.caption)
    assert any(
        "Set your DeepSeek API key" in item.value for item in app.warning
    )
    assert app.text_input(key="settings_model").value == "deepseek-flash"
    assert app.text_input(key="settings_api_key").value == ""


def test_save_stores_key_and_model_in_session():
    app = make_app()

    app.text_input(key="settings_model").set_value("deepseek-chat")
    app.text_input(key="settings_api_key").set_value("sk-new-test")
    app.button(key="settings_save").click().run()

    assert not app.exception
    assert any(
        "Status: Configured for this session" in item.value
        for item in app.caption
    )
    assert any("Current model: deepseek-chat" in item.value for item in app.caption)
    assert any("Settings saved" in item.value for item in app.success)


def test_blank_key_keeps_the_session_key():
    app = make_app()

    app.text_input(key="settings_api_key").set_value("sk-old-test")
    app.button(key="settings_save").click().run()

    app.text_input(key="settings_model").set_value("deepseek-chat")
    app.button(key="settings_save").click().run()

    assert any(
        "Status: Configured for this session" in item.value
        for item in app.caption
    )
    assert any("Current model: deepseek-chat" in item.value for item in app.caption)


def test_remove_key_clears_the_session_key():
    app = make_app()

    app.text_input(key="settings_api_key").set_value("sk-old-test")
    app.button(key="settings_save").click().run()

    app.checkbox(key="settings_clear_key").set_value(True)
    app.button(key="settings_save").click().run()

    assert not app.exception
    assert any("Status: Not configured" in item.value for item in app.caption)
    assert any(
        "Set your DeepSeek API key" in item.value for item in app.warning
    )


def test_production_setting_does_not_hide_the_form(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    app = make_app()

    assert not app.exception
    keys = [widget.key for widget in app.text_input]
    assert "settings_model" in keys
    assert "settings_api_key" in keys


def test_rejects_a_new_key_and_clear_together():
    app = make_app()

    app.checkbox(key="settings_clear_key").set_value(True)
    app.text_input(key="settings_api_key").set_value("sk-new-test")
    app.button(key="settings_save").click().run()

    assert any(
        "either a new key or removal" in item.value for item in app.error
    )
