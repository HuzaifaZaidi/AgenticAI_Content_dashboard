"""Repository contract for curriculum data.

The UI and services depend on this Protocol, never on a concrete source.
`SampleCurriculumRepository` implements it today; a MySQL implementation will
satisfy the same contract later.
"""

from __future__ import annotations

from typing import Protocol

from dashboard.models import (
    Chapter,
    Cohort,
    Course,
    CurriculumCounts,
    Journey,
    Lesson,
    LessonSummary,
    Module,
    Track,
)


class NotFoundError(Exception):
    """Raised when a requested entity does not exist."""


class CurriculumRepository(Protocol):
    def list_cohorts(self) -> list[Cohort]: ...

    def get_course(self, course_id: int) -> Course: ...

    def list_tracks(self, course_id: int | None = None) -> list[Track]: ...

    def counts(self) -> CurriculumCounts:
        """Aggregate counts for the dashboard header. One call, not N+1."""
        ...

    def list_modules(self, track_id: int) -> list[Module]: ...

    def list_chapters(self, module_id: int) -> list[Chapter]: ...

    def list_lessons(self, chapter_id: int) -> list[LessonSummary]: ...

    def get_lesson(self, lesson_id: int) -> Lesson: ...

    def list_journeys_for_track(self, track_id: int) -> list[Journey]:
        """Journeys containing at least one lesson from this track.

        This is a derived relationship: the schema has no explicit
        journey-to-track link.
        """
        ...
