import re

from fastapi.testclient import TestClient

from dashboard.api.main import create_app


def _client(settings) -> TestClient:
    return TestClient(create_app(settings=settings))


def test_index_is_the_react_entrypoint(settings):
    body = _client(settings).get("/").text

    assert 'id="root"' in body
    assert "/assets/" in body


def test_built_assets_are_served(settings):
    client = _client(settings)
    body = client.get("/").text
    assets = re.findall(r'(?:src|href)="(/assets/[^"]+)"', body)

    assert assets
    for path in assets:
        response = client.get(path)
        assert response.status_code == 200
        assert response.content


def test_spa_routes_return_the_entrypoint(settings):
    client = _client(settings)

    for path in ("/history", "/settings", "/curriculum"):
        response = client.get(path)
        assert response.status_code == 200
        assert 'id="root"' in response.text


def test_unknown_api_is_not_the_spa(settings):
    response = _client(settings).get("/api/does-not-exist")

    assert response.status_code == 404


def test_index_has_no_inline_scripts(settings):
    body = _client(settings).get("/").text

    assert "onclick=" not in body
    assert 'src="/assets/' in body


def test_assets_revalidate_and_api_is_not_cached(settings):
    client = _client(settings)

    body = client.get("/").text
    asset = re.search(r'(?:src|href)="(/assets/[^"]+)"', body).group(1)

    assert client.get("/").headers["cache-control"] == "no-cache"
    assert client.get(asset).headers["cache-control"] == "no-cache"
    assert client.get("/api/health").headers["cache-control"] == "no-store"
