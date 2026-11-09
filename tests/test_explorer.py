from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from dashboard.config import load_settings
from dashboard.repositories.sample import SampleCurriculumRepository
from dashboard.services.explorer import ExplorerService
from dashboard.storage.db import GenerationStore

SAMPLE = Path(__file__).parents[1] / "data" / "sample_curriculum.json"
APP = Path(__file__).parents[1] / "app.py"


@pytest.fixture(autouse=True)
def no_live_provider(monkeypatch, tmp_path):
    """Keep tests independent of the developer's real .env, DB, and caches."""
    monkeypatch.setenv("DEEPSEEK_API_KEY", "")
    monkeypatch.setenv("METABASE_URL", "")
    monkeypatch.setenv("METABASE_API_KEY", "")
    monkeypatch.setenv("APP_DB_PATH", str(tmp_path / "test.sqlite3"))
    st.cache_resource.clear()
    yield
    st.cache_resource.clear()


@pytest.fixture
def service():
    return ExplorerService(SampleCurriculumRepository.from_file(SAMPLE))


def cohort_key(course_id=1):
    return f"filter_cohort_{course_id}"


def choose_cohort(app, index=1, course_id=1):
    """Pick a real cohort; index 0 is the placeholder."""
    app.selectbox(key=cohort_key(course_id)).select_index(index).run()
    return app


def test_service_lists_courses(service):
    assert [course.name for course in service.list_courses()] == [
        "MS in Computer Science",
        "Web Development Program",
    ]


def test_service_filters_cohorts_by_course(service):
    assert [cohort.name for cohort in service.list_cohorts(1)] == [
        "MS-CS Feb 2025",
        "MS-CS Jan 2025",
    ]
    assert [cohort.name for cohort in service.list_cohorts(2)] == [
        "Web Dev Jan 2025"
    ]


def test_service_lists_unassigned_cohorts(service):
    assert [cohort.name for cohort in service.list_unassigned_cohorts()] == [
        "Legacy Cohort",
        "Empty Batch",
    ]


def test_service_resolves_the_cohort_course(service):
    cohort = service.list_cohorts(1)[0]
    assert service.get_course(cohort.course_id).name == "MS in Computer Science"


def test_service_lists_tracks_for_a_course(service):
    course = service.get_course(1)
    assert [track.name for track in service.list_tracks(course.id)] == [
        "Data Science",
        "Empty Track",
        "Machine Learning",
    ]


def test_service_walks_the_hierarchy(service):
    cohort = service.list_cohorts(1)[0]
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
    cohort = service.list_cohorts(1)[0]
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
    ) == (5, 2, 4, 4, 5, 9)


def test_app_starts_with_a_cohort_placeholder():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    assert not app.exception
    assert app.title[0].value == "Alma Content Studio"
    assert app.sidebar.radio(key="nav").value == "Curriculum"
    assert (
        app.selectbox(key="filter_course").value.name
        == "MS in Computer Science"
    )
    assert app.selectbox(key=cohort_key(1)).value is None
    assert list(app.selectbox(key=cohort_key(1)).options)[0] == (
        "— choose a cohort —"
    )
    assert "tree_track_1" not in [button.key for button in app.button]
    assert any("Select a cohort" in item.value for item in app.info)
    assert any("5 cohorts" in caption.value for caption in app.caption)
    assert any("9 lessons" in caption.value for caption in app.caption)


def test_course_and_tracks_render_under_the_cohort():
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app = choose_cohort(app)

    assert any("MS in Computer Science" in item.value for item in app.markdown)
    assert "Data Science" in app.button(key="tree_track_1").label
    assert "Machine Learning" in app.button(key="tree_track_3").label
    assert "Empty Track" in app.button(key="tree_track_4").label
    assert "tree_module_1_10" not in [button.key for button in app.button]


def test_expanding_track_module_chapter_reveals_lessons():
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app = choose_cohort(app)

    app.button(key="tree_track_1").click().run()
    assert "Python Foundations" in app.button(key="tree_module_1_10").label
    assert "Statistics" in app.button(key="tree_module_1_11").label

    app.button(key="tree_module_1_10").click().run()
    assert "Python Basics" in app.button(key="tree_chapter_1_10_101").label
    assert "Advanced Python" in app.button(key="tree_chapter_1_10_100").label

    app.button(key="tree_chapter_1_10_101").click().run()
    assert (
        app.button(key="tree_lesson_1_10_101_1010").label
        == "Python Basics Review · #1010"
    )
    assert (
        app.button(key="tree_lesson_1_10_101_1011").label
        == "Loops and Conditionals · #1011"
    )


def test_selecting_a_lesson_fills_the_generation_panel():
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app = choose_cohort(app)

    app.button(key="tree_track_1").click().run()
    app.button(key="tree_module_1_10").click().run()
    app.button(key="tree_chapter_1_10_101").click().run()
    app.button(key="tree_lesson_1_10_101_1010").click().run()

    assert any("Python Basics Review" in item.value for item in app.markdown)
    assert any(
        "MS-CS Feb 2025 / MS in Computer Science / Data Science / "
        "Python Foundations / Python Basics" in caption.value
        for caption in app.caption
    )
    assert app.checkbox(key="option_html").value is True
    assert app.button(key="generate_button").label == "Generate Content"
    assert app.download_button(key="download_html_button").disabled is True
    assert app.download_button(key="download_quiz_button").disabled is True


def test_resolve_question_count_uses_custom_only_when_selected():
    from dashboard.ui.curriculum import _resolve_question_count

    assert _resolve_question_count(5, 12) == 5
    assert _resolve_question_count(8, 12) == 8
    assert _resolve_question_count("Custom", 12) == 12


def test_custom_quiz_count_field_appears_and_accepts_a_value():
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app = choose_cohort(app)
    app.button(key="tree_track_1").click().run()
    app.button(key="tree_module_1_10").click().run()
    app.button(key="tree_chapter_1_10_101").click().run()
    app.button(key="tree_lesson_1_10_101_1010").click().run()

    app.selectbox(key="option_questions").select_index(3).run()

    field = app.number_input(key="option_questions_custom")
    assert field.value == 8
    field.set_value(12).run()
    assert app.number_input(key="option_questions_custom").value == 12


def test_no_lesson_selected_keeps_the_panel_empty():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    assert any("Select a lesson from the tree." in item.value for item in app.info)
    assert "option_html" not in [checkbox.key for checkbox in app.checkbox]


def test_switching_cohorts_clears_expansion_and_selection():
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app = choose_cohort(app)

    app.button(key="tree_track_1").click().run()
    app.button(key="tree_module_1_10").click().run()
    app.button(key="tree_chapter_1_10_101").click().run()
    app.button(key="tree_lesson_1_10_101_1010").click().run()

    app.selectbox(key=cohort_key(1)).select_index(2).run()

    assert any("MS in Computer Science" in item.value for item in app.markdown)
    assert "tree_module_1_10" not in [button.key for button in app.button]
    assert any("Select a lesson from the tree." in item.value for item in app.info)


def test_switching_courses_filters_cohorts_and_clears_selection():
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app = choose_cohort(app)
    app.button(key="tree_track_1").click().run()
    app.button(key="tree_module_1_10").click().run()

    app.selectbox(key="filter_course").select_index(1).run()

    assert (
        app.selectbox(key="filter_course").value.name
        == "Web Development Program"
    )
    assert list(app.selectbox(key=cohort_key(2)).options) == [
        "— choose a cohort —",
        "Web Dev Jan 2025",
    ]
    assert app.selectbox(key=cohort_key(2)).value is None
    assert "tree_module_1_10" not in [button.key for button in app.button]
    assert any("Select a cohort" in item.value for item in app.info)


def test_history_page_starts_empty():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    app.sidebar.radio(key="nav").set_value("Generation History").run()

    assert not app.exception
    assert any("No generations yet" in message.value for message in app.info)


def test_settings_page_renders_deepseek_fields():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    app.sidebar.radio(key="nav").set_value("Settings").run()

    assert not app.exception
    assert any("Settings" in item.value for item in app.subheader)
    keys = [widget.key for widget in app.text_input]
    assert "settings_model" in keys
    assert "settings_api_key" in keys


def test_generation_without_a_key_asks_for_one():
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app = choose_cohort(app)
    app.button(key="tree_track_1").click().run()
    app.button(key="tree_module_1_10").click().run()
    app.button(key="tree_chapter_1_10_101").click().run()
    app.button(key="tree_lesson_1_10_101_1010").click().run()

    assert any(
        "Set your DeepSeek API key in Settings" in item.value
        for item in app.warning
    )
    assert app.button(key="generate_button").disabled is True


def test_session_key_enables_generation():
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app.session_state["user_deepseek_api_key"] = "sk-test-only"
    app.run()

    app = choose_cohort(app)
    app.button(key="tree_track_1").click().run()
    app.button(key="tree_module_1_10").click().run()
    app.button(key="tree_chapter_1_10_101").click().run()
    app.button(key="tree_lesson_1_10_101_1010").click().run()

    assert not any(
        "Set your DeepSeek API key in Settings" in item.value
        for item in app.warning
    )
    assert app.button(key="generate_button").disabled is False


def test_unique_track_names_stay_friendly():
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app = choose_cohort(app)

    assert app.button(key="tree_track_1").label == "▸ Data Science"
    assert app.button(key="tree_track_3").label == "▸ Machine Learning"


def test_duplicate_track_names_show_type_and_id():
    def app_fn():
        from dashboard.models import (
            Chapter,
            Cohort,
            Course,
            CurriculumCounts,
            LessonSummary,
            Module,
            Track,
        )
        from dashboard.services.explorer import ExplorerService
        from dashboard.ui.curriculum import render_curriculum

        class Repo:
            def list_courses(self):
                return [Course(id=1, name="Course")]

            def list_cohorts(self, course_id):
                return [Cohort(id="c1", name="Cohort", course_id=course_id)]

            def list_unassigned_cohorts(self):
                return []

            def get_course(self, course_id):
                return Course(id=course_id, name="Course")

            def counts(self):
                return CurriculumCounts(1, 1, 2, 1, 1, 1)

            def list_tracks(self, course_id):
                return [
                    Track(
                        id=60,
                        course_id=course_id,
                        name="AI Engineering",
                        track_type="specialisation",
                    ),
                    Track(
                        id=62,
                        course_id=course_id,
                        name="AI Engineering",
                        track_type="specialisation",
                    ),
                ]

            def list_modules(self, track_id):
                return [Module(id=1, track_id=track_id, name="Module")]

            def list_chapters(self, module_id):
                return [Chapter(id=1, module_id=module_id, name="Chapter")]

            def list_lessons(self, chapter_id):
                return [
                    LessonSummary(id=1, chapter_id=chapter_id, name="Lesson")
                ]

            def list_lesson_activities(self, lesson_id):
                return []

            def list_journeys_for_track(self, track_id):
                return []

        render_curriculum(ExplorerService(Repo()), provider=None)

    app = AppTest.from_function(app_fn, default_timeout=15).run()
    app = choose_cohort(app)
    assert app.button(key="tree_track_60").label.endswith(
        "AI Engineering · specialisation · #60"
    )
    assert app.button(key="tree_track_62").label.endswith(
        "AI Engineering · specialisation · #62"
    )


def test_track_without_authored_lessons_shows_a_note():
    def app_fn():
        from dashboard.models import (
            Chapter,
            Cohort,
            Course,
            CurriculumCounts,
            LessonSummary,
            Module,
            Track,
        )
        from dashboard.services.explorer import ExplorerService
        from dashboard.ui.curriculum import render_curriculum

        class Repo:
            def list_courses(self):
                return [Course(id=1, name="Course")]

            def list_cohorts(self, course_id):
                return [Cohort(id="c1", name="Cohort", course_id=course_id)]

            def list_unassigned_cohorts(self):
                return []

            def get_course(self, course_id):
                return Course(id=course_id, name="Course")

            def counts(self):
                return CurriculumCounts(1, 1, 1, 0, 0, 0)

            def list_tracks(self, course_id):
                return [
                    Track(
                        id=2,
                        course_id=course_id,
                        name="Empty Track",
                        track_type="foundation",
                    )
                ]

            def list_modules(self, track_id):
                return []

            def list_chapters(self, module_id):
                return [Chapter(id=1, module_id=module_id, name="Chapter")]

            def list_lessons(self, chapter_id):
                return [
                    LessonSummary(id=1, chapter_id=chapter_id, name="Lesson")
                ]

            def list_lesson_activities(self, lesson_id):
                return []

            def list_journeys_for_track(self, track_id):
                return []

        render_curriculum(ExplorerService(Repo()), provider=None)

    app = AppTest.from_function(app_fn, default_timeout=15).run()
    app = choose_cohort(app)
    app.button(key="tree_track_2").click().run()

    assert not app.exception
    assert any(
        "No authored lessons yet." in item.value for item in app.caption
    )


def test_duplicate_course_names_show_id():
    def app_fn():
        from dashboard.models import (
            Chapter,
            Cohort,
            Course,
            CurriculumCounts,
            LessonSummary,
            Module,
            Track,
        )
        from dashboard.services.explorer import ExplorerService
        from dashboard.ui.curriculum import render_curriculum

        class Repo:
            def list_courses(self):
                return [
                    Course(id=1, name="Same"),
                    Course(id=2, name="Same"),
                ]

            def list_cohorts(self, course_id):
                return [Cohort(id="c1", name="Cohort", course_id=course_id)]

            def list_unassigned_cohorts(self):
                return []

            def get_course(self, course_id):
                return Course(id=course_id, name="Same")

            def counts(self):
                return CurriculumCounts(1, 2, 1, 1, 1, 1)

            def list_tracks(self, course_id):
                return [Track(id=1, course_id=course_id, name="Track")]

            def list_modules(self, track_id):
                return [Module(id=1, track_id=track_id, name="Module")]

            def list_chapters(self, module_id):
                return [Chapter(id=1, module_id=module_id, name="Chapter")]

            def list_lessons(self, chapter_id):
                return [
                    LessonSummary(id=1, chapter_id=chapter_id, name="Lesson")
                ]

            def list_lesson_activities(self, lesson_id):
                return []

            def list_journeys_for_track(self, track_id):
                return []

        render_curriculum(ExplorerService(Repo()), provider=None)

    app = AppTest.from_function(app_fn, default_timeout=15).run()
    assert list(app.selectbox(key="filter_course").options) == [
        "Same · #1",
        "Same · #2",
    ]

    finder_options = list(app.selectbox(key="find_cohort").options)
    assert len(finder_options) == len(set(finder_options))
    assert any("course #1" in option for option in finder_options)
    assert any("course #2" in option for option in finder_options)

    app.selectbox(key="find_cohort").select_index(1).run()
    assert app.selectbox(key="filter_course").value.id == 1
    app.selectbox(key="find_cohort").select_index(2).run()
    assert app.selectbox(key="filter_course").value.id == 2


def test_selecting_lesson_does_not_render_source_content():
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app = choose_cohort(app)
    app.button(key="tree_track_1").click().run()
    app.button(key="tree_module_1_10").click().run()
    app.button(key="tree_chapter_1_10_101").click().run()
    app.button(key="tree_lesson_1_10_101_1010").click().run()

    assert not any(
        "Recap of syntax and types." in item.value for item in app.markdown
    )


def test_selected_lesson_shows_strapi_id_and_activity_links():
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app = choose_cohort(app)
    app.button(key="tree_track_1").click().run()
    app.button(key="tree_module_1_10").click().run()
    app.button(key="tree_chapter_1_10_101").click().run()
    app.button(key="tree_lesson_1_10_101_1010").click().run()

    assert any(
        "Strapi lesson ID: 1010" in item.value for item in app.caption
    )
    assert "Python Basics Review · #1010" in app.button(
        key="tree_lesson_1_10_101_1010"
    ).label

    table = app.dataframe[0].value
    assert list(table.columns) == ["Activity", "Link"]
    assert "Python Basics Quiz" in list(table["Activity"])
    quiz_row = table[table["Activity"] == "Python Basics Quiz"].iloc[0]
    assert quiz_row["Link"].startswith("https://")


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

        class Provider:
            def complete_json(self, **kwargs):
                raise AssertionError("model should not be called")

        class Repo:
            def list_courses(self):
                return [Course(id=1, name="Course")]

            def list_cohorts(self, course_id):
                return [Cohort(id="c1", name="Cohort", course_id=course_id)]

            def list_unassigned_cohorts(self):
                return []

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
            ExplorerService(Repo()), Provider(), SourceResolver(fetcher=Fetcher())
        )

    app = AppTest.from_function(app_fn, default_timeout=15).run()
    app = choose_cohort(app)
    app.button(key="tree_track_1").click().run()
    app.button(key="tree_module_1_1").click().run()
    app.button(key="tree_chapter_1_1_1").click().run()
    app.button(key="tree_lesson_1_1_1_1").click().run()
    app.button(key="generate_button").click().run()

    errors = [item.value for item in app.error]
    assert any("not published" in value for value in errors), (
        errors,
        [item.value for item in app.info],
        [item.value for item in app.caption],
        app.exception,
    )
    assert not app.exception


def test_empty_cohorts_are_not_in_the_selector():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    assert list(app.selectbox(key="filter_course").options) == [
        "MS in Computer Science",
        "Web Development Program",
        "Cohorts without a verified curriculum",
    ]
    assert list(app.selectbox(key=cohort_key(1)).options) == [
        "— choose a cohort —",
        "MS-CS Feb 2025",
        "MS-CS Jan 2025",
    ]


def test_unassigned_cohorts_are_visible_in_their_own_group():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    options = list(app.selectbox(key="filter_course").options)
    app.selectbox(key="filter_course").select_index(
        options.index("Cohorts without a verified curriculum")
    ).run()

    assert list(app.selectbox(key=cohort_key(0)).options) == [
        "— choose a cohort —",
        "Legacy Cohort",
        "Empty Batch",
    ]
    assert app.selectbox(key=cohort_key(0)).value is None
    app.selectbox(key=cohort_key(0)).select_index(1).run()
    assert any(
        "no reachable curriculum" in item.value.lower() for item in app.info
    )
    assert "tree_track_1" not in [button.key for button in app.button]


def test_find_a_cohort_sets_its_course_and_cohort():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    finder = app.selectbox(key="find_cohort")
    labels = list(finder.options)
    target = next(
        label for label in labels if label.startswith("Web Dev Jan 2025")
    )
    finder.select_index(labels.index(target)).run()

    assert (
        app.selectbox(key="filter_course").value.name
        == "Web Development Program"
    )
    assert app.selectbox(key=cohort_key(2)).value.name == "Web Dev Jan 2025"


def test_find_a_cohort_sets_a_cohort_in_the_same_course():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    finder = app.selectbox(key="find_cohort")
    labels = list(finder.options)
    target = next(
        label for label in labels if label.startswith("MS-CS Jan 2025")
    )
    finder.select_index(labels.index(target)).run()

    assert (
        app.selectbox(key="filter_course").value.name
        == "MS in Computer Science"
    )
    assert app.selectbox(key=cohort_key(1)).value.name == "MS-CS Jan 2025"


def test_manual_cohort_change_clears_the_finder_selection():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    finder = app.selectbox(key="find_cohort")
    labels = list(finder.options)
    target = next(
        label for label in labels if label.startswith("MS-CS Jan 2025")
    )
    app.selectbox(key="find_cohort").select_index(labels.index(target)).run()
    assert app.selectbox(key=cohort_key(1)).value.name == "MS-CS Jan 2025"

    # Options are [placeholder, MS-CS Feb 2025, MS-CS Jan 2025].
    app.selectbox(key=cohort_key(1)).select_index(1).run()
    assert app.selectbox(key=cohort_key(1)).value.name == "MS-CS Feb 2025"
    assert app.selectbox(key="find_cohort").value is None

    labels = list(app.selectbox(key="find_cohort").options)
    target = next(
        label for label in labels if label.startswith("MS-CS Jan 2025")
    )
    app.selectbox(key="find_cohort").select_index(labels.index(target)).run()
    assert app.selectbox(key=cohort_key(1)).value.name == "MS-CS Jan 2025"


def test_choosing_the_cohort_placeholder_clears_the_finder():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    finder = app.selectbox(key="find_cohort")
    labels = list(finder.options)
    target = next(
        label for label in labels if label.startswith("MS-CS Jan 2025")
    )
    finder.select_index(labels.index(target)).run()
    assert app.selectbox(key=cohort_key(1)).value.name == "MS-CS Jan 2025"

    app.selectbox(key=cohort_key(1)).select_index(0).run()

    assert app.selectbox(key=cohort_key(1)).value is None
    assert app.selectbox(key="find_cohort").value is None


def test_find_a_cohort_can_reach_an_unassigned_cohort():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    finder = app.selectbox(key="find_cohort")
    labels = list(finder.options)
    target = next(
        label for label in labels if label.startswith("Empty Batch — Cohorts")
    )
    finder.select_index(labels.index(target)).run()

    assert (
        app.selectbox(key="filter_course").value.name
        == "Cohorts without a verified curriculum"
    )
    assert app.selectbox(key=cohort_key(0)).value.name == "Empty Batch"


def test_shared_nodes_across_expanded_tracks_get_unique_keys():
    def app_fn():
        from dashboard.models import (
            Chapter,
            Cohort,
            Course,
            CurriculumCounts,
            LessonSummary,
            Module,
            Track,
        )
        from dashboard.services.explorer import ExplorerService
        from dashboard.ui.curriculum import render_curriculum

        class Repo:
            def list_courses(self):
                return [Course(id=1, name="Course")]

            def list_cohorts(self, course_id):
                return [Cohort(id="c1", name="Cohort", course_id=course_id)]

            def list_unassigned_cohorts(self):
                return []

            def get_course(self, course_id):
                return Course(id=1, name="Course")

            def counts(self):
                return CurriculumCounts(1, 1, 2, 1, 1, 1)

            def list_tracks(self, course_id):
                return [
                    Track(id=1, course_id=course_id, name="Same Track"),
                    Track(id=2, course_id=course_id, name="Same Track"),
                ]

            def list_modules(self, track_id):
                # The same module row is linked to both tracks.
                return [Module(id=226, track_id=track_id, name="Shared Module")]

            def list_chapters(self, module_id):
                return [Chapter(id=10, module_id=module_id, name="Shared Chapter")]

            def list_lessons(self, chapter_id):
                return [
                    LessonSummary(id=100, chapter_id=chapter_id, name="Shared Lesson")
                ]

            def list_lesson_activities(self, lesson_id):
                return []

            def list_journeys_for_track(self, track_id):
                return []

        render_curriculum(ExplorerService(Repo()), provider=None)

    app = AppTest.from_function(app_fn, default_timeout=15).run()
    app = choose_cohort(app)
    app.button(key="tree_track_1").click().run()
    app.button(key="tree_track_2").click().run()
    assert not app.exception, [str(item.value) for item in app.exception]

    module_keys = [b.key for b in app.button if b.key.startswith("tree_module_")]
    assert len(module_keys) == 2
    assert len(set(module_keys)) == 2

    app.button(key=module_keys[0]).click().run()
    assert not app.exception, [str(item.value) for item in app.exception]
    chapter_keys = [b.key for b in app.button if b.key.startswith("tree_chapter_")]
    assert len(chapter_keys) == 2
    assert len(set(chapter_keys)) == 2

    app.button(key=chapter_keys[0]).click().run()
    assert not app.exception, [str(item.value) for item in app.exception]
    lesson_keys = [b.key for b in app.button if b.key.startswith("tree_lesson_")]
    assert len(lesson_keys) == 2
    assert len(set(lesson_keys)) == 2


def test_empty_nodes_are_not_rendered():
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app = choose_cohort(app)

    assert "tree_track_4" in [button.key for button in app.button]
    app.button(key="tree_track_4").click().run()
    assert any(
        "No authored lessons yet." in item.value for item in app.caption
    )

    app.selectbox(key="filter_course").select_index(1).run()
    app.selectbox(key=cohort_key(2)).select_index(1).run()
    app.button(key="tree_track_2").click().run()
    assert "tree_module_2_21" not in [button.key for button in app.button]

    app.button(key="tree_module_2_20").click().run()
    assert "tree_chapter_2_20_201" not in [button.key for button in app.button]


def test_empty_lesson_is_not_rendered():
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app = choose_cohort(app)

    app.button(key="tree_track_3").click().run()
    app.button(key="tree_module_3_12").click().run()
    app.button(key="tree_chapter_3_12_120").click().run()

    assert "tree_lesson_3_12_120_1200" in [button.key for button in app.button]
    assert "tree_lesson_3_12_120_1201" in [button.key for button in app.button]
    assert "tree_lesson_3_12_120_1202" not in [button.key for button in app.button]


def test_material_only_lesson_reports_no_source_without_calling_model():
    def app_fn():
        from dashboard.models import (
            Chapter,
            Cohort,
            Course,
            CurriculumCounts,
            Lesson,
            LessonSummary,
            Module,
            Track,
        )
        from dashboard.services.explorer import ExplorerService
        from dashboard.services.sources import SourceResolver
        from dashboard.ui.curriculum import render_curriculum

        class Provider:
            def complete_json(self, **kwargs):
                raise AssertionError("model should not be called")

        class Repo:
            def list_courses(self):
                return [Course(id=1, name="Course")]

            def list_cohorts(self, course_id):
                return [Cohort(id="c1", name="Cohort", course_id=course_id)]

            def list_unassigned_cohorts(self):
                return []

            def get_course(self, course_id):
                return Course(id=1, name="Course")

            def counts(self):
                return CurriculumCounts(1, 1, 1, 1, 1, 1)

            def list_tracks(self, course_id):
                return [Track(id=1, course_id=course_id, name="Track")]

            def list_modules(self, track_id):
                return [Module(id=1, track_id=track_id, name="Module")]

            def list_chapters(self, module_id):
                return [Chapter(id=1, module_id=module_id, name="Chapter")]

            def list_lessons(self, chapter_id):
                return [LessonSummary(id=1, chapter_id=chapter_id, name="Lesson")]

            def get_lesson(self, lesson_id):
                return Lesson(id=1, chapter_id=1, name="Lesson", content="")

            def list_lesson_activities(self, lesson_id):
                return []

            def list_journeys_for_track(self, track_id):
                return []

        class Fetcher:
            def get(self, url):
                return ""

            def post_json(self, url, payload):
                return {}

        render_curriculum(
            ExplorerService(Repo()), Provider(), SourceResolver(fetcher=Fetcher())
        )

    app = AppTest.from_function(app_fn, default_timeout=15).run()
    app = choose_cohort(app)
    app.button(key="tree_track_1").click().run()
    app.button(key="tree_module_1_1").click().run()
    app.button(key="tree_chapter_1_1_1").click().run()
    app.button(key="tree_lesson_1_1_1_1").click().run()
    app.button(key="generate_button").click().run()

    assert any("no usable source" in item.value for item in app.error)
    assert not app.exception


def test_hidden_lesson_journey_is_not_shown():
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app = choose_cohort(app)

    app.button(key="tree_track_3").click().run()

    assert not any("Hidden Lesson Journey" in item.value for item in app.caption)


def test_successful_generation_is_saved_and_enables_download():
    def app_fn():
        from dashboard.ai.provider import AIResult
        from dashboard.config import load_settings
        from dashboard.models import (
            Chapter,
            Cohort,
            Course,
            CurriculumCounts,
            Lesson,
            LessonSummary,
            Module,
            Track,
        )
        from dashboard.services.explorer import ExplorerService
        from dashboard.services.sources import SourceResolver
        from dashboard.storage.db import GenerationStore
        from dashboard.ui.curriculum import render_curriculum

        class Provider:
            def complete_json(self, *, system, user):
                return AIResult(
                    data={
                        "title": "Generated Lesson",
                        "objectives": ["Explain the source"],
                        "sections": [
                            {"heading": "Body", "body_html": "<p>Content</p>"}
                        ],
                        "key_takeaways": ["One idea"],
                        "full_html": "<p>Content</p>",
                    },
                    model="fake-model",
                    tokens_in=10,
                    tokens_out=20,
                )

        class Repo:
            def list_courses(self):
                return [Course(id=1, name="Course")]

            def list_cohorts(self, course_id):
                return [Cohort(id="c1", name="Cohort", course_id=course_id)]

            def list_unassigned_cohorts(self):
                return []

            def get_course(self, course_id):
                return Course(id=1, name="Course")

            def counts(self):
                return CurriculumCounts(1, 1, 1, 1, 1, 1)

            def list_tracks(self, course_id):
                return [Track(id=1, course_id=course_id, name="Track")]

            def list_modules(self, track_id):
                return [Module(id=1, track_id=track_id, name="Module")]

            def list_chapters(self, module_id):
                return [Chapter(id=1, module_id=module_id, name="Chapter")]

            def list_lessons(self, chapter_id):
                return [LessonSummary(id=1, chapter_id=chapter_id, name="Lesson")]

            def get_lesson(self, lesson_id):
                return Lesson(
                    id=1,
                    chapter_id=1,
                    name="Lesson",
                    content="Source text for generation.",
                )

            def list_lesson_activities(self, lesson_id):
                return []

            def list_journeys_for_track(self, track_id):
                return []

        class Fetcher:
            def get(self, url):
                return ""

            def post_json(self, url, payload):
                return {}

        render_curriculum(
            ExplorerService(Repo()),
            Provider(),
            SourceResolver(fetcher=Fetcher()),
            GenerationStore(load_settings().sqlite_path),
        )

    app = AppTest.from_function(app_fn, default_timeout=15).run()
    app = choose_cohort(app)
    app.button(key="tree_track_1").click().run()
    app.button(key="tree_module_1_1").click().run()
    app.button(key="tree_chapter_1_1_1").click().run()
    app.button(key="tree_lesson_1_1_1_1").click().run()
    app.checkbox(key="option_quiz").set_value(False).run()
    app.button(key="generate_button").click().run()

    assert not app.exception
    store = GenerationStore(load_settings().sqlite_path)
    rows = store.list_recent()
    assert len(rows) == 1
    assert rows[0]["kind"] == "lesson"
    assert rows[0]["tokens_in"] == 10
    assert app.download_button(key="download_html_button").disabled is False
