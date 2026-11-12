from fastapi.testclient import TestClient

from dashboard.api.main import create_app
from dashboard.repositories.factory import RepositoryChoice
from tests.api.fakes import FakeRepository, RepositoryFactory


def make_client(settings, factory):
    client = TestClient(create_app(settings=settings, repository_factory=factory))
    token = client.post("/api/session").json()["token"]
    return client, {"X-Session-Token": token}


def test_catalog_exposes_source_counts_and_pairs(settings):
    client, headers = make_client(settings, RepositoryFactory())

    body = client.get("/api/catalog", headers=headers).json()

    assert body["source"] == "sample"
    assert body["data_source_label"] == "Synthetic sample"
    assert body["counts"]["lessons"] == 1
    assert body["courses"][0]["label"] == "Course"
    assert body["unassigned_course"]["id"] == 0
    assert any(pair["course_id"] == 0 for pair in body["cohorts"])
    assert any(pair["course_id"] == 1 for pair in body["cohorts"])


def test_reload_rebuilds_the_repository(settings):
    factory = RepositoryFactory()
    client, headers = make_client(settings, factory)

    client.get("/api/catalog", headers=headers)
    response = client.post("/api/reload", headers=headers)

    assert response.json() == {"ok": True}
    assert factory.calls == 2


def test_catalog_reports_sample_fallback_error(settings):
    choice = RepositoryChoice(
        FakeRepository(), "sample", "ConnectionError: metabase down"
    )
    client, headers = make_client(settings, RepositoryFactory(choice))

    body = client.get("/api/catalog", headers=headers).json()

    assert body["source"] == "sample"
    assert body["error"] == "ConnectionError: metabase down"
