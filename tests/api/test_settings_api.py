from fastapi.testclient import TestClient

from dashboard.api.main import create_app
from tests.api.fakes import RepositoryFactory


def make_client(settings):
    client = TestClient(
        create_app(settings=settings, repository_factory=RepositoryFactory())
    )
    token = client.post("/api/session").json()["token"]
    return client, {"X-Session-Token": token}


def test_settings_start_unconfigured(settings):
    client, headers = make_client(settings)

    body = client.get("/api/session/config", headers=headers).json()

    assert body["configured"] is False
    assert body["model"] == "deepseek-flash"


def test_save_stores_key_and_model(settings):
    client, headers = make_client(settings)

    response = client.put(
        "/api/session/config",
        headers=headers,
        json={"model": "deepseek-chat", "api_key": "sk-test"},
    )

    assert response.json()["configured"] is True
    assert response.json()["model"] == "deepseek-chat"
    assert "sk-test" not in response.text


def test_blank_key_keeps_the_session_key(settings):
    client, headers = make_client(settings)
    client.put(
        "/api/session/config",
        headers=headers,
        json={"model": "deepseek-flash", "api_key": "sk-old"},
    )

    response = client.put(
        "/api/session/config",
        headers=headers,
        json={"model": "deepseek-chat"},
    )

    assert response.json()["configured"] is True
    assert response.json()["model"] == "deepseek-chat"


def test_remove_key_clears_it(settings):
    client, headers = make_client(settings)
    client.put(
        "/api/session/config",
        headers=headers,
        json={"model": "deepseek-flash", "api_key": "sk-old"},
    )

    response = client.put(
        "/api/session/config",
        headers=headers,
        json={"model": "deepseek-flash", "clear_key": True},
    )

    assert response.json()["configured"] is False


def test_rejects_a_new_key_and_clear_together(settings):
    client, headers = make_client(settings)

    response = client.put(
        "/api/session/config",
        headers=headers,
        json={"model": "deepseek-flash", "api_key": "sk-new", "clear_key": True},
    )

    assert response.status_code == 422
    assert "either a new key or removal" in response.json()["error"]["message"]


def test_rejects_a_key_with_whitespace(settings):
    client, headers = make_client(settings)

    response = client.put(
        "/api/session/config",
        headers=headers,
        json={"model": "deepseek-flash", "api_key": "sk new"},
    )

    assert response.status_code == 422
    assert "must not contain spaces" in response.json()["error"]["message"]


def test_rejects_a_model_with_spaces(settings):
    client, headers = make_client(settings)

    response = client.put(
        "/api/session/config",
        headers=headers,
        json={"model": "bad model"},
    )

    assert response.status_code == 422
    assert "Model must be a non-empty name" in response.json()["error"]["message"]
