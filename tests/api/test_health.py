from fastapi.testclient import TestClient

from dashboard.api.main import create_app


def test_health_returns_ok(settings):
    client = TestClient(create_app(settings=settings))

    assert client.get("/api/health").json() == {"status": "ok"}


def test_index_is_served(settings):
    client = TestClient(create_app(settings=settings))

    response = client.get("/")

    assert response.status_code == 200
    assert '<div id="root"' in response.text


def test_security_headers_are_present(settings):
    client = TestClient(create_app(settings=settings))

    response = client.get("/")

    assert "default-src 'self'" in response.headers["content-security-policy"]
    assert response.headers["x-content-type-options"] == "nosniff"
