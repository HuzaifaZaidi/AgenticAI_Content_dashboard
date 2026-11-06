from pathlib import Path

from dashboard.config import Settings
from dashboard.repositories.factory import build_repository
from dashboard.repositories.metabase_client import MetabaseError
from dashboard.repositories.sample import SampleCurriculumRepository

SAMPLE = Path(__file__).parents[1] / "data" / "sample_curriculum.json"


def test_sample_when_metabase_is_not_configured():
    choice = build_repository(Settings(), SAMPLE)

    assert choice.source == "sample"
    assert choice.error == ""
    assert isinstance(choice.repository, SampleCurriculumRepository)


def test_live_when_configured_and_construction_succeeds():
    marker = object()

    choice = build_repository(
        Settings(metabase_url="https://metabase.example", metabase_api_key="key"),
        SAMPLE,
        live_factory=lambda client: marker,
    )

    assert choice.source == "live"
    assert choice.repository is marker


def test_live_failure_falls_back_to_sample_with_a_visible_error():
    def failing_factory(client):
        raise MetabaseError("unauthorized")

    choice = build_repository(
        Settings(metabase_url="https://metabase.example", metabase_api_key="key"),
        SAMPLE,
        live_factory=failing_factory,
    )

    assert choice.source == "sample"
    assert isinstance(choice.repository, SampleCurriculumRepository)
    assert "MetabaseError" in choice.error
    assert "unauthorized" in choice.error
