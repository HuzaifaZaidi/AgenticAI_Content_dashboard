from fastapi.testclient import TestClient

from dashboard.api.main import create_app


def test_index_contains_the_shell_ids(settings):
    body = TestClient(create_app(settings=settings)).get("/").text

    for element_id in (
        "nav-curriculum",
        "nav-history",
        "nav-settings",
        "reload-data",
        "counts",
        "global-banner",
        "view-curriculum",
        "view-history",
        "view-settings",
        "find-cohort",
        "course-select",
        "cohort-select",
        "tree",
        "generation-panel",
        "history-table",
        "settings",
    ):
        assert f'id="{element_id}"' in body


def test_index_has_no_inline_scripts(settings):
    body = TestClient(create_app(settings=settings)).get("/").text

    assert "onclick=" not in body
    assert body.count("<script") == 1
    assert "/assets/app.js" in body


def test_frontend_assets_are_served(settings):
    client = TestClient(create_app(settings=settings))

    script = client.get("/assets/app.js")
    styles = client.get("/assets/styles.css")

    assert script.status_code == 200
    assert "javascript" in script.headers["content-type"]
    assert styles.status_code == 200
    assert "text/css" in styles.headers["content-type"]


def test_assets_revalidate_and_api_is_not_cached(settings):
    client = TestClient(create_app(settings=settings))

    assert client.get("/").headers["cache-control"] == "no-cache"
    assert (
        client.get("/assets/styles.css").headers["cache-control"]
        == "no-cache"
    )
    assert client.get("/api/health").headers["cache-control"] == "no-store"
