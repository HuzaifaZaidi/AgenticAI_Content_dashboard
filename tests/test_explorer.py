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
    ]


def test_service_resolves_the_cohort_course(service):
    cohort = service.list_cohorts()[0]
    assert service.get_course(cohort.course_id).name == "MS in Computer Science"


def test_service_lists_tracks_for_a_course(service):
    course = service.get_course(1)
    assert [track.name for track in service.list_tracks(course.id)] == [
        "Data Science",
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
    track = service.list_tracks(1)[0]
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
    ) == (3, 2, 3, 4, 5, 9)


def test_app_starts_with_the_latest_cohort():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    assert not app.exception
    assert app.title[0].value == "Program Internal Dashboard"
    assert app.sidebar.radio(key="nav").value == "Curriculum"
    assert app.selectbox(key="filter_cohort").value.name == "MS-CS Feb 2025"
    assert any("3 cohorts" in caption.value for caption in app.caption)
    assert any("9 lessons" in caption.value for caption in app.caption)


def test_course_and_tracks_render_under_the_cohort():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    assert any("MS in Computer Science" in item.value for item in app.markdown)
    assert "Data Science" in app.button(key="tree_track_1").label
    assert "Machine Learning" in app.button(key="tree_track_3").label
    assert "tree_track_4" not in [button.key for button in app.button]
    assert "tree_module_10" not in [button.key for button in app.button]


def test_expanding_track_module_chapter_reveals_lessons():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    app.button(key="tree_track_1").click().run()
    assert "Python Foundations" in app.button(key="tree_module_10").label
    assert "Statistics" in app.button(key="tree_module_11").label

    app.button(key="tree_module_10").click().run()
    assert "Python Basics" in app.button(key="tree_chapter_101").label
    assert "Advanced Python" in app.button(key="tree_chapter_100").label

    app.button(key="tree_chapter_101").click().run()
    assert app.button(key="tree_lesson_1010").label == "Python Basics Review"
    assert app.button(key="tree_lesson_1011").label == "Loops and Conditionals"


def test_selecting_a_lesson_fills_the_generation_panel():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    app.button(key="tree_track_1").click().run()
    app.button(key="tree_module_10").click().run()
    app.button(key="tree_chapter_101").click().run()
    app.button(key="tree_lesson_1010").click().run()

    assert any("Python Basics Review" in item.value for item in app.markdown)
    assert any(
        "MS-CS Feb 2025 / MS in Computer Science / Data Science / "
        "Python Foundations / Python Basics" in caption.value
        for caption in app.caption
    )
    assert app.checkbox(key="option_html").value is True
    assert app.button(key="generate_button").label == "Generate Content"
    assert app.button(key="download_html_button").disabled is True


def test_no_lesson_selected_keeps_the_panel_empty():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    assert any("Select a lesson from the tree." in item.value for item in app.info)
    assert "option_html" not in [checkbox.key for checkbox in app.checkbox]


def test_switching_cohorts_clears_expansion_and_selection():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    app.button(key="tree_track_1").click().run()
    app.button(key="tree_module_10").click().run()
    app.button(key="tree_chapter_101").click().run()
    app.button(key="tree_lesson_1010").click().run()

    app.selectbox(key="filter_cohort").select_index(2).run()

    assert any("Web Development Program" in item.value for item in app.markdown)
    assert "tree_module_10" not in [button.key for button in app.button]
    assert any("Select a lesson from the tree." in item.value for item in app.info)


def test_history_page_is_an_honest_placeholder():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    app.sidebar.radio(key="nav").set_value("Generation History").run()

    assert not app.exception
    assert any("P9" in message.value for message in app.info)


def test_track_labels_include_type_and_id():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    assert "foundation · #1" in app.button(key="tree_track_1").label


def test_activities_table_links_or_mentions():
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app.button(key="tree_track_1").click().run()
    app.button(key="tree_module_10").click().run()
    app.button(key="tree_chapter_101").click().run()
    app.button(key="tree_lesson_1010").click().run()

    table = app.dataframe[0].value
    assert list(table.columns) == ["Activity", "Details", "Link"]
    assert table.loc[0, "Link"] != table.loc[0, "Link"]  # NaN: no link
    assert table.loc[1, "Link"].startswith("https://")
    assert "questions" in table.loc[1, "Details"]


def test_unpublished_notion_message_and_no_generation():
    def app_fn():
        from dashboard.models import (
            Chapter,
            Cohort,
            Course,
            CurriculumCounts,
            Lesson,
            LessonSource,
            LessonSummary,
            Module,
            Track,
        )
        from dashboard.services.explorer import ExplorerService
        from dashboard.services.sources import SourceResolver
        from dashboard.ui.curriculum import render_curriculum

        class Repo:
            def list_cohorts(self):
                return [Cohort(id="c1", name="Cohort", course_id=1)]

            def get_course(self, course_id):
                return Course(id=1, name="Course")

            def counts(self):
                return CurriculumCounts(1, 1, 1, 1, 1, 1)

            def list_tracks(self, course_id):
                return [Track(id=1, course_id=course_id, name="Track One")]

            def list_modules(self, track_id):
                return [Module(id=1, track_id=track_id, name="Module One")]

            def list_chapters(self, module_id):
                return [Chapter(id=1, module_id=module_id, name="Chapter One")]

            def list_lessons(self, chapter_id):
                return [
                    LessonSummary(id=1, chapter_id=chapter_id, name="Lesson One")
                ]

            def get_lesson(self, lesson_id):
                return Lesson(
                    id=1,
                    chapter_id=0,
                    name="Lesson One",
                    content="",
                    sources=(
                        LessonSource(
                            "notion", "3801a19a561780cf95d5e862b2f2fe85"
                        ),
                    ),
                )

            def list_lesson_activities(self, lesson_id):
                return []

            def list_journeys_for_track(self, track_id):
                return []

        class Fetcher:
            def get(self, url):
                return ""

            def post_json(self, url, payload):
                return {"recordMap": {"block": {}}}

        render_curriculum(
            ExplorerService(Repo()), None, SourceResolver(fetcher=Fetcher())
        )

    app = AppTest.from_function(app_fn, default_timeout=15).run()
    app.button(key="tree_track_1").click().run()
    app.button(key="tree_module_1").click().run()
    app.button(key="tree_chapter_1").click().run()
    app.button(key="tree_lesson_1").click().run()

    assert any("not published" in item.value for item in app.caption)
    assert app.button(key="generate_button").disabled is True


def test_empty_cohorts_are_not_in_the_selector():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    assert list(app.selectbox(key="filter_cohort").options) == [
        "MS-CS Feb 2025",
        "MS-CS Jan 2025",
        "Web Dev Jan 2025",
    ]


def test_empty_nodes_are_not_rendered():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    assert "tree_track_4" not in [button.key for button in app.button]

    app.selectbox(key="filter_cohort").select_index(2).run()
    app.button(key="tree_track_2").click().run()
    assert "tree_module_21" not in [button.key for button in app.button]

    app.button(key="tree_module_20").click().run()
    assert "tree_chapter_201" not in [button.key for button in app.button]


def test_empty_lesson_is_not_rendered():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    app.button(key="tree_track_3").click().run()
    app.button(key="tree_module_12").click().run()
    app.button(key="tree_chapter_120").click().run()

    assert "tree_lesson_1200" in [button.key for button in app.button]
    assert "tree_lesson_1201" in [button.key for button in app.button]
    assert "tree_lesson_1202" not in [button.key for button in app.button]


def test_material_only_lesson_disables_generation():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    app.button(key="tree_track_3").click().run()
    app.button(key="tree_module_12").click().run()
    app.button(key="tree_chapter_120").click().run()
    app.button(key="tree_lesson_1201").click().run()

    assert app.button(key="generate_button").disabled is True
    assert any("no usable source" in item.value for item in app.caption)
    assert any("no usable source" in item.value for item in app.info)


def test_hidden_lesson_journey_is_not_shown():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    app.button(key="tree_track_3").click().run()

    assert not any("Hidden Lesson Journey" in item.value for item in app.caption)
