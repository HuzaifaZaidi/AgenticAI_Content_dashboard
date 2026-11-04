from pathlib import Path

import pytest

from dashboard.repositories.base import NotFoundError
from dashboard.repositories.sample import SampleCurriculumRepository

FIXTURE = Path(__file__).parents[1] / "data" / "sample_curriculum.json"


@pytest.fixture
def repo():
    return SampleCurriculumRepository.from_file(FIXTURE)


def test_tracks_are_sorted_by_name(repo):
    assert [track.name for track in repo.list_tracks()] == [
        "Data Science",
        "Web Development",
    ]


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
        journey.name for track in repo.list_tracks() for journey in repo.list_journeys_for_track(track.id)
    }
    assert "Empty Journey" not in all_names


def test_track_without_journeys_returns_empty_list(repo):
    data = {
        "tracks": [{"id": 1, "name": "Empty Track"}],
        "modules": [],
        "chapters": [],
        "lessons": [],
        "journeys": [{"id": 9, "name": "Some Journey", "lesson_ids": []}],
    }
    empty_repo = SampleCurriculumRepository(data)
    assert empty_repo.list_journeys_for_track(1) == []


def test_broken_foreign_key_is_rejected():
    data = {
        "tracks": [{"id": 1, "name": "Track"}],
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
        "tracks": [
            {"id": 1, "name": "First"},
            {"id": 1, "name": "Second"},
        ],
        "modules": [],
        "chapters": [],
        "lessons": [],
        "journeys": [],
    }
    with pytest.raises(ValueError, match="duplicate id"):
        SampleCurriculumRepository(data)
