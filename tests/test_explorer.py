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


def test_service_lists_cohorts(service):
    assert [cohort.name for cohort in service.list_cohorts()] == [
        "MS-CS Feb 2025",
        "MS-CS Jan 2025",
        "Web Dev Jan 2025",
        "Legacy Cohort",
        "Empty Batch",
    ]


def test_service_resolves_the_cohort_course(service):
    cohort = service.list_cohorts()[0]
    assert service.get_course(cohort.course_id).name == "MS in Computer Science"


def test_service_lists_tracks_for_a_course(service):
    course = service.get_course(1)
    assert [track.name for track in service.list_tracks(course.id)] == [
        "Data Science",
        "Empty Track",
        "Machine Learning",
    ]


def test_service_walks_the_hierarchy(service):
    cohort = service.list_cohorts()[0]
    course = service.get_course(cohort.course_id)
    track = service.list_tracks(course.id)[0]
    module = service.list_modules(track.id)[0]
    chapter = service.list_chapters(module.id)[0]
    lesson = service.list_lessons(chapter.id)[0]

    assert course.name == "MS in Computer Science"
    assert track.name == "Data Science"
    assert module.name == "Python Foundations"
    assert chapter.name == "Python Basics"
    assert lesson.name == "Python Basics Review"


def test_breadcrumb_omits_missing_levels(service):
    cohort = service.list_cohorts()[0]
    course = service.get_course(cohort.course_id)
    track = service.list_tracks(course.id)[0]
    module = service.list_modules(track.id)[0]
    chapter = service.list_chapters(module.id)[0]

    assert service.breadcrumb(
        cohort=cohort, course=course, track=track
    ) == "MS-CS Feb 2025 / MS in Computer Science / Data Science"
    assert service.breadcrumb(
        track=track, module=module, chapter=chapter
    ) == "Data Science / Python Foundations / Python Basics"


def test_journeys_for_track_returns_derived_matches(service):
    track = service.list_tracks()[0]
    assert [journey.name for journey in service.journeys_for_track(track.id)] == [
        "Data Science Pro"
    ]


def test_counts_come_from_one_repository_call(service):
    counts = service.counts()
    assert (
        counts.cohorts,
        counts.courses,
        counts.tracks,
        counts.modules,
        counts.chapters,
        counts.lessons,
    ) == (5, 3, 4, 5, 6, 8)


def test_app_starts_without_exception():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    assert not app.exception
    assert app.title[0].value == "Program Internal Dashboard"
    assert app.sidebar.radio(key="nav").value == "Curriculum"
    assert any("5 cohorts" in caption.value for caption in app.caption)
    assert any("8 lessons" in caption.value for caption in app.caption)


def test_filters_cascade_from_track_to_chapter():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    assert app.selectbox(key="filter_track").value.name == "Data Science"
    assert app.selectbox(key="filter_module_1").value.name == "Python Foundations"
    assert app.selectbox(key="filter_chapter_10").value.name == "Python Basics"


def test_lessons_list_is_scoped_to_the_chapter():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    options = list(app.radio(key="lesson_choice_101").options)
    assert options == ["Python Basics Review", "Loops and Conditionals"]


def test_generation_controls_exist_and_export_is_disabled():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    assert app.checkbox(key="option_html").value is True
    assert app.button(key="generate_button").label == "Generate Content"
    assert app.button(key="download_html_button").disabled is True


def test_history_page_is_an_honest_placeholder():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    app.sidebar.radio(key="nav").set_value("Generation History").run()

    assert not app.exception
    assert any("P9" in message.value for message in app.info)
