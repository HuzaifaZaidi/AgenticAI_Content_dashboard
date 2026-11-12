"""Shared fakes: no network, no model, no real curriculum."""

from __future__ import annotations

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
from dashboard.repositories.base import NotFoundError
from dashboard.repositories.factory import RepositoryChoice


class FakeRepository:
    def list_courses(self):
        return [Course(id=1, name="Course")]

    def list_cohorts(self, course_id):
        if course_id != 1:
            return []
        return [Cohort(id="c1", name="Cohort", course_id=course_id)]

    def list_unassigned_cohorts(self):
        return [Cohort(id="u1", name="Loose", course_id=None)]

    def get_course(self, course_id):
        if course_id != 1:
            raise NotFoundError(f"course {course_id}")
        return Course(id=course_id, name="Course")

    def counts(self):
        return CurriculumCounts(
            cohorts=2,
            courses=1,
            tracks=1,
            modules=1,
            chapters=1,
            lessons=1,
        )

    def list_tracks(self, course_id):
        return [Track(id=1, course_id=course_id, name="Track")]

    def list_modules(self, track_id):
        return [Module(id=1, track_id=track_id, name="Module")]

    def list_chapters(self, module_id):
        return [Chapter(id=1, module_id=module_id, name="Chapter")]

    def list_lessons(self, chapter_id):
        return [LessonSummary(id=1, chapter_id=chapter_id, name="Lesson")]

    def get_lesson(self, lesson_id):
        if lesson_id != 1:
            raise NotFoundError(f"lesson {lesson_id}")
        return Lesson(
            id=lesson_id,
            chapter_id=1,
            name="Lesson",
            content="secret source text that must never reach the browser",
        )

    def list_lesson_activities(self, lesson_id):
        return []

    def list_journeys_for_track(self, track_id):
        return []


class RepositoryFactory:
    def __init__(self, choice: RepositoryChoice | None = None) -> None:
        self.choice = choice or RepositoryChoice(FakeRepository(), "sample")
        self.calls = 0

    def __call__(self) -> RepositoryChoice:
        self.calls += 1
        return self.choice
