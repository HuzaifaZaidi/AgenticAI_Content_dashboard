from pathlib import Path

import pytest

from dashboard.repositories.base import NotFoundError
from dashboard.repositories.sample import SampleCurriculumRepository

FIXTURE = Path(__file__).parents[1] / "data" / "sample_curriculum.json"


@pytest.fixture
def repo():
    return SampleCurriculumRepository.from_file(FIXTURE)


def test_courses_are_only_those_reachable_from_a_cohort(repo):
    assert [course.name for course in repo.list_courses()] == [
        "MS in Computer Science",
        "Web Development Program",
    ]


def test_cohorts_are_filtered_by_course(repo):
    assert [cohort.name for cohort in repo.list_cohorts(1)] == [
        "MS-CS Feb 2025",
        "MS-CS Jan 2025",
    ]
    assert [cohort.name for cohort in repo.list_cohorts(2)] == [
        "Web Dev Jan 2025"
    ]


def test_unknown_course_raises_when_listing_cohorts(repo):
    with pytest.raises(NotFoundError):
        repo.list_cohorts(999)


def test_unassigned_cohorts_are_listed_separately(repo):
    assert [cohort.name for cohort in repo.list_unassigned_cohorts()] == [
        "Legacy Cohort",
        "Empty Batch",
    ]
    assert [cohort.name for cohort in repo.list_cohorts(1)] == [
        "MS-CS Feb 2025",
        "MS-CS Jan 2025",
    ]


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
    all_names = {
        journey.name
        for course in repo.list_courses()
        for cohort in repo.list_cohorts(course.id)
        for track in repo.list_tracks(cohort.course_id)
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
    assert [cohort.name for cohort in repo.list_cohorts(1)] == [
        "MS-CS Feb 2025",
        "MS-CS Jan 2025",
    ]
    assert [cohort.name for cohort in repo.list_cohorts(2)] == [
        "Web Dev Jan 2025"
    ]


def test_get_course_returns_the_course(repo):
    assert repo.get_course(1).name == "MS in Computer Science"


def test_unknown_course_raises(repo):
    with pytest.raises(NotFoundError):
        repo.get_course(999)
    with pytest.raises(NotFoundError):
        repo.list_tracks(999)


def test_empty_cohorts_are_hidden(repo):
    names = [cohort.name for cohort in repo.list_cohorts(1)]
    assert "Legacy Cohort" not in names
    assert "Empty Batch" not in names


def test_empty_track_is_listed_but_its_children_are_hidden(repo):
    assert "Empty Track" in [track.name for track in repo.list_tracks(1)]
    assert repo.list_modules(4) == []
    assert [module.name for module in repo.list_modules(2)] == ["Web Basics"]
    assert [chapter.name for chapter in repo.list_chapters(20)] == ["HTML and CSS"]
    assert [lesson.name for lesson in repo.list_lessons(120)] == [
        "What is Machine Learning?",
        "Video: ML Pipeline",
    ]


def test_lesson_with_only_materials_is_visible():
    data = {
        "courses": [{"id": 1, "name": "Course"}],
        "cohorts": [{"id": "c1", "name": "Cohort", "course_id": 1}],
        "tracks": [{"id": 1, "course_id": 1, "name": "Track"}],
        "modules": [{"id": 1, "track_id": 1, "name": "Module"}],
        "chapters": [{"id": 1, "module_id": 1, "name": "Chapter"}],
        "lessons": [
            {
                "id": 1,
                "chapter_id": 1,
                "name": "Video Lesson",
                "content": "",
                "materials": ["video"],
            },
            {
                "id": 2,
                "chapter_id": 1,
                "name": "Empty Lesson",
                "content": "",
                "materials": [],
            },
            {
                "id": 3,
                "chapter_id": 1,
                "name": "Whitespace Lesson",
                "content": "   ",
                "materials": [],
            },
        ],
        "journeys": [],
    }
    repo = SampleCurriculumRepository(data)
    assert [lesson.name for lesson in repo.list_lessons(1)] == ["Video Lesson"]


def test_journeys_linked_only_to_hidden_lessons_are_absent(repo):
    assert "Hidden Lesson Journey" not in [
        journey.name for journey in repo.list_journeys_for_track(3)
    ]


def test_counts_exclude_courses_without_a_cohort():
    data = {
        "courses": [
            {"id": 1, "name": "Reachable"},
            {"id": 2, "name": "Orphan"},
        ],
        "cohorts": [{"id": "c1", "name": "Cohort", "course_id": 1}],
        "tracks": [
            {"id": 1, "course_id": 1, "name": "Reachable Track"},
            {"id": 2, "course_id": 2, "name": "Orphan Track"},
        ],
        "modules": [
            {"id": 1, "track_id": 1, "name": "Reachable Module"},
            {"id": 2, "track_id": 2, "name": "Orphan Module"},
        ],
        "chapters": [
            {"id": 1, "module_id": 1, "name": "Reachable Chapter"},
            {"id": 2, "module_id": 2, "name": "Orphan Chapter"},
        ],
        "lessons": [
            {"id": 1, "chapter_id": 1, "name": "Reachable Lesson", "content": "text"},
            {"id": 2, "chapter_id": 2, "name": "Orphan Lesson", "content": "text"},
        ],
        "journeys": [],
    }
    counts = SampleCurriculumRepository(data).counts()
    assert (
        counts.cohorts,
        counts.courses,
        counts.tracks,
        counts.modules,
        counts.chapters,
        counts.lessons,
    ) == (1, 1, 1, 1, 1, 1)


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


def test_sample_activities_only_present(repo):
    activities = repo.list_lesson_activities(1010)

    assert [activity.kind for activity in activities] == ["reading", "quiz"]
    assert activities[0].url == ""
    assert activities[1].detail.startswith("quiz")


def test_sample_track_types(repo):
    assert repo.list_tracks(1)[0].track_type == "foundation"


def test_live_and_sample_satisfy_the_contract():
    from dashboard.repositories.metabase import MetabaseCurriculumRepository

    assert callable(SampleCurriculumRepository.list_lesson_activities)
    assert callable(MetabaseCurriculumRepository.list_lesson_activities)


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
