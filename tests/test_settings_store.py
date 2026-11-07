import os
from pathlib import Path

import pytest

from dashboard.services.settings_store import save_deepseek_settings


def read_env(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_writes_model_and_key_and_preserves_unrelated_values(
    tmp_path, monkeypatch
):
    env = tmp_path / ".env"
    env.write_text(
        "METABASE_URL=https://example.test\nDEEPSEEK_MODEL=old-model\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("DEEPSEEK_MODEL", "old-model")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)

    path = save_deepseek_settings(
        model="deepseek-chat",
        api_key="sk-test-new",
        dotenv_path=env,
    )

    text = read_env(path)
    assert "METABASE_URL=https://example.test" in text
    assert "deepseek-chat" in text
    assert "sk-test-new" in text
    assert os.environ["DEEPSEEK_MODEL"] == "deepseek-chat"
    assert os.environ["DEEPSEEK_API_KEY"] == "sk-test-new"


def test_blank_key_keeps_the_existing_key(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text(
        "DEEPSEEK_MODEL=old-model\nDEEPSEEK_API_KEY=sk-old-test\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("DEEPSEEK_MODEL", "old-model")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-old-test")

    save_deepseek_settings(
        model="deepseek-flash",
        api_key="   ",
        dotenv_path=env,
    )

    text = read_env(env)
    assert "sk-old-test" in text
    assert os.environ["DEEPSEEK_API_KEY"] == "sk-old-test"
    assert os.environ["DEEPSEEK_MODEL"] == "deepseek-flash"


def test_clear_key_removes_it(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text(
        "DEEPSEEK_MODEL=old-model\nDEEPSEEK_API_KEY=sk-old-test\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("DEEPSEEK_MODEL", "old-model")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-old-test")

    save_deepseek_settings(
        model="deepseek-flash",
        api_key="",
        clear_api_key=True,
        dotenv_path=env,
    )

    text = read_env(env)
    assert "DEEPSEEK_API_KEY" not in text
    assert "DEEPSEEK_API_KEY" not in os.environ


def test_creates_the_dotenv_file_when_missing(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    monkeypatch.setenv("DEEPSEEK_MODEL", "old-model")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)

    path = save_deepseek_settings(
        model="deepseek-chat",
        api_key="sk-test-new",
        dotenv_path=env,
    )

    assert path == env
    assert env.exists()
    text = read_env(env)
    assert "deepseek-chat" in text
    assert "sk-test-new" in text


@pytest.mark.parametrize("model", ["", "   ", "bad\nmodel", "bad model"])
def test_rejects_invalid_model(tmp_path, model):
    with pytest.raises(ValueError):
        save_deepseek_settings(
            model=model,
            api_key="sk-test",
            dotenv_path=tmp_path / ".env",
        )


def test_rejects_a_multiline_api_key(tmp_path):
    with pytest.raises(ValueError):
        save_deepseek_settings(
            model="deepseek-chat",
            api_key="sk-test\nsk-other",
            dotenv_path=tmp_path / ".env",
        )
