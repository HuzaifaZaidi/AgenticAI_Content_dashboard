from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from dashboard.repositories.sample import SampleCurriculumRepository
from dashboard.services.explorer import ExplorerService

SAMPLE = Path(__file__).parents[1] / "data" / "sample_curriculum.json"
APP = Path(__file__).parents[1] / "app.py"


@pytest.fixture
def service():
    return ExplorerService(SampleCurriculumRepository.from_file(SAMPLE))


def test_service_lists_tracks(service):
    assert [track.name for track in service.list_tracks()] == [
        "Data Science",
        "Web Development",
    ]


def test_service_walks_the_hierarchy(service):
    track = service.list_tracks()[0]
    module = service.list_modules(track.id)[0]
    chapter = service.list_chapters(module.id)[0]
    lesson = service.list_lessons(chapter.id)[0]

    assert module.name == "Python Foundations"
    assert chapter.name == "Python Basics"
    assert lesson.name == "Python Basics Review"


def test_breadcrumb_omits_missing_levels(service):
    track = service.list_tracks()[0]
    module = service.list_modules(track.id)[0]
    chapter = service.list_chapters(module.id)[0]

    assert service.breadcrumb(track, None, None) == "Data Science"
    assert service.breadcrumb(track, module, chapter) == (
        "Data Science / Python Foundations / Python Basics"
    )


def test_journeys_for_track_returns_derived_matches(service):
    track = service.list_tracks()[0]
    assert [journey.name for journey in service.journeys_for_track(track.id)] == [
        "Data Science Pro"
    ]


def test_counts_come_from_one_repository_call(service):
    counts = service.counts()
    assert (counts.tracks, counts.modules, counts.chapters, counts.lessons) == (
        2,
        3,
        4,
        6,
    )


def test_app_starts_without_exception():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    assert not app.exception
    assert app.title[0].value == "Program Internal Dashboard"
    assert [metric.label for metric in app.metric] == [
        "Tracks",
        "Modules",
        "Chapters",
        "Lessons",
    ]
    assert [metric.value for metric in app.metric] == ["2", "3", "4", "6"]
    assert app.sidebar.radio(key="nav").value == "Generate Content"


def test_generate_page_is_preview_only():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    assert app.selectbox(key="track_generate").value.name == "Data Science"
    assert app.selectbox(key="level_generate").disabled is True
    assert app.button(key="generate_button").disabled is True
    assert app.button(key="download_button").disabled is True


def test_explorer_page_shows_selected_lesson():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    app.sidebar.radio(key="nav").set_value("Curriculum Explorer").run()

    assert not app.exception
    assert app.header[0].value == "Python Basics Review"
    assert app.selectbox(key="track_explorer").value.name == "Data Science"
