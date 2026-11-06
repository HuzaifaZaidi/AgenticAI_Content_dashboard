from pathlib import Path

import pytest

from dashboard.repositories.base import NotFoundError
from dashboard.repositories.sample import SampleCurriculumRepository

FIXTURE = Path(__file__).parents[1] / "data" / "sample_curriculum.json"


@pytest.fixture
def repo():
    return SampleCurriculumRepository.from_file(FIXTURE)


def test_tracks_are_scoped_to_their_course(repo):
    assert [track.name for track in repo.list_tracks(1)] == [
        "Data Science",
        "Empty Track",
        "Machine Learning",
    ]
    assert [track.name for track in repo.list_tracks(2)] == ["Web Development"]
    assert repo.list_tracks(3) == []


def test_modules_follow_position_order(repo):
    assert [module.name for module in repo.list_modules(1)] == [
        "Python Foundations",
        "Statistics",
    ]


def test_chapters_follow_position_not_name(repo):
    # "Python Basics" (position 1) must come before "Advanced Python" (position 2).
    assert [chapter.name for chapter in repo.list_chapters(10)] == [
        "Python Basics",
        "Advanced Python",
    ]


def test_lessons_are_summaries_without_content(repo):
    lessons = repo.list_lessons(100)
    assert [lesson.name for lesson in lessons] == ["Intro to Python", "Variables"]
    assert not hasattr(lessons[0], "content")


def test_get_lesson_returns_markdown(repo):
    lesson = repo.get_lesson(1000)
    assert lesson.name == "Intro to Python"
    assert lesson.content.startswith("### What is Python?")


def test_unknown_ids_raise(repo):
    with pytest.raises(NotFoundError):
        repo.list_modules(999)
    with pytest.raises(NotFoundError):
        repo.get_lesson(999)


def test_journeys_are_derived_from_lessons(repo):
    assert [journey.name for journey in repo.list_journeys_for_track(1)] == [
        "Data Science Pro"
    ]
    assert [journey.name for journey in repo.list_journeys_for_track(2)] == [
        "Web Basics Journey"
    ]


def test_empty_journeys_never_appear(repo):
    course_ids = {
        cohort.course_id
        for cohort in repo.list_cohorts()
        if cohort.course_id is not None
    }
    all_names = {
        journey.name
        for course_id in course_ids
        for track in repo.list_tracks(course_id)
        for journey in repo.list_journeys_for_track(track.id)
    }
    assert "Empty Journey" not in all_names


def test_track_without_journeys_returns_empty_list(repo):
    data = {
        "courses": [{"id": 1, "name": "Course"}],
        "cohorts": [],
        "tracks": [{"id": 1, "course_id": 1, "name": "Empty Track"}],
        "modules": [],
        "chapters": [],
        "lessons": [],
        "journeys": [{"id": 9, "name": "Some Journey", "lesson_ids": []}],
    }
    empty_repo = SampleCurriculumRepository(data)
    assert empty_repo.list_journeys_for_track(1) == []


def test_broken_foreign_key_is_rejected():
    data = {
        "courses": [{"id": 1, "name": "Course"}],
        "cohorts": [],
        "tracks": [{"id": 1, "course_id": 1, "name": "Track"}],
        "modules": [],
        "chapters": [],
        "lessons": [
            {
                "id": 10,
                "chapter_id": 404,
                "name": "Orphan",
                "content": "text",
            }
        ],
        "journeys": [],
    }
    with pytest.raises(ValueError, match="missing chapter"):
        SampleCurriculumRepository(data)


def test_duplicate_ids_are_rejected():
    data = {
        "courses": [{"id": 1, "name": "Course"}],
        "cohorts": [],
        "tracks": [
            {"id": 1, "course_id": 1, "name": "First"},
            {"id": 1, "course_id": 1, "name": "Second"},
        ],
        "modules": [],
        "chapters": [],
        "lessons": [],
        "journeys": [],
    }
    with pytest.raises(ValueError, match="duplicate id"):
        SampleCurriculumRepository(data)


def test_cohorts_are_sorted_by_start_date_then_name(repo):
    assert [cohort.name for cohort in repo.list_cohorts()] == [
        "MS-CS Feb 2025",
        "MS-CS Jan 2025",
        "Web Dev Jan 2025",
        "Legacy Cohort",
        "Empty Batch",
    ]


def test_get_course_returns_the_course(repo):
    assert repo.get_course(1).name == "MS in Computer Science"


def test_unknown_course_raises(repo):
    with pytest.raises(NotFoundError):
        repo.get_course(999)
    with pytest.raises(NotFoundError):
        repo.list_tracks(999)


def test_cohort_without_a_course_is_allowed(repo):
    legacy = next(
        cohort for cohort in repo.list_cohorts() if cohort.name == "Legacy Cohort"
    )
    assert legacy.course_id is None


def test_track_with_missing_course_is_rejected():
    data = {
        "courses": [{"id": 1, "name": "Course"}],
        "cohorts": [],
        "tracks": [{"id": 1, "course_id": 404, "name": "Orphan"}],
        "modules": [],
        "chapters": [],
        "lessons": [],
        "journeys": [],
    }
    with pytest.raises(ValueError, match="missing course"):
        SampleCurriculumRepository(data)


def test_cohort_with_missing_course_is_rejected():
    data = {
        "courses": [{"id": 1, "name": "Course"}],
        "cohorts": [{"id": "c1", "name": "Cohort", "course_id": 404}],
        "tracks": [],
        "modules": [],
        "chapters": [],
        "lessons": [],
        "journeys": [],
    }
    with pytest.raises(ValueError, match="missing course"):
        SampleCurriculumRepository(data)


def test_duplicate_cohort_ids_are_rejected():
    data = {
        "courses": [{"id": 1, "name": "Course"}],
        "cohorts": [
            {"id": "c1", "name": "First", "course_id": 1},
            {"id": "c1", "name": "Second", "course_id": 1},
        ],
        "tracks": [],
        "modules": [],
        "chapters": [],
        "lessons": [],
        "journeys": [],
    }
    with pytest.raises(ValueError, match="duplicate id"):
        SampleCurriculumRepository(data)
