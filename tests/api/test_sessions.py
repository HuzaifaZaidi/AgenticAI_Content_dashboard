from base64 import urlsafe_b64decode

from fastapi.testclient import TestClient

from dashboard.api.main import create_app


def _client(settings) -> TestClient:
    return TestClient(create_app(settings=settings))


def _token(client: TestClient) -> str:
    return client.post("/api/session").json()["token"]


def test_create_session_returns_32_byte_token(settings):
    token = _token(_client(settings))

    assert len(urlsafe_b64decode(token + "==")) == 32


def test_missing_and_unknown_tokens_are_401(settings):
    client = _client(settings)

    missing = client.get("/api/session/config")
    unknown = client.get(
        "/api/session/config", headers={"X-Session-Token": "nope"}
    )

    assert missing.status_code == 401
    assert missing.json()["error"]["code"] == "no_session"
    assert unknown.status_code == 401


def test_two_sessions_are_independent(settings):
    client = _client(settings)

    assert _token(client) != _token(client)


def test_config_starts_unconfigured_with_default_model(settings):
    client = _client(settings)
    token = _token(client)

    body = client.get(
        "/api/session/config", headers={"X-Session-Token": token}
    ).json()

    assert body == {
        "configured": False,
        "model": "deepseek-flash",
        "base_url": "https://api.deepseek.com",
    }


def test_rate_limit_returns_429(settings):
    client = _client(settings)

    responses = [client.get("/api/session/config") for _ in range(241)]

    assert responses[239].status_code == 401
    assert responses[240].status_code == 429
    assert responses[240].json()["error"]["code"] == "rate_limited"
