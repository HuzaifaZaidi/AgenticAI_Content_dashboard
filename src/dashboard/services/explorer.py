"""Explorer service: selection logic kept out of Streamlit.

The UI only renders; these functions can be tested without a browser.
"""

from __future__ import annotations

from dashboard.models import (
    Chapter,
    Cohort,
    Course,
    CurriculumCounts,
    Journey,
    Lesson,
    LessonActivity,
    LessonSummary,
    Module,
    Track,
)
from dashboard.repositories.base import CurriculumRepository


class ExplorerService:
    def __init__(self, repository: CurriculumRepository) -> None:
        self._repo = repository

    def list_courses(self) -> list[Course]:
        return self._repo.list_courses()

    def list_cohorts(self, course_id: int) -> list[Cohort]:
        return self._repo.list_cohorts(course_id)

    def list_unassigned_cohorts(self) -> list[Cohort]:
        return self._repo.list_unassigned_cohorts()

    def get_course(self, course_id: int) -> Course:
        return self._repo.get_course(course_id)

    def list_tracks(self, course_id: int) -> list[Track]:
        return self._repo.list_tracks(course_id)

    def counts(self) -> CurriculumCounts:
        return self._repo.counts()

    def list_modules(self, track_id: int) -> list[Module]:
        return self._repo.list_modules(track_id)

    def list_chapters(self, module_id: int) -> list[Chapter]:
        return self._repo.list_chapters(module_id)

    def list_lessons(self, chapter_id: int) -> list[LessonSummary]:
        return self._repo.list_lessons(chapter_id)

    def get_lesson(self, lesson_id: int) -> Lesson:
        return self._repo.get_lesson(lesson_id)

    def list_lesson_activities(self, lesson_id: int) -> list[LessonActivity]:
        return self._repo.list_lesson_activities(lesson_id)

    def journeys_for_track(self, track_id: int) -> list[Journey]:
        """Derived journeys for a track. Empty means none, not an error."""
        return self._repo.list_journeys_for_track(track_id)

    @staticmethod
    def breadcrumb(
        cohort: Cohort | None = None,
        course: Course | None = None,
        track: Track | None = None,
        module: Module | None = None,
        chapter: Chapter | None = None,
    ) -> str:
        parts = [
            entity.name
            for entity in (cohort, course, track, module, chapter)
            if entity is not None
        ]
        return " / ".join(parts)
