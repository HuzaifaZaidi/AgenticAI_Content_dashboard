"""Repository contract for curriculum data.

The UI and services depend on this Protocol, never on a concrete source.
`SampleCurriculumRepository` implements it today; a MySQL implementation will
satisfy the same contract later.

Visibility invariant: the ``list_*`` methods return only nodes whose subtree
contains a usable lesson. A lesson is usable when it has Markdown, a source
link, or a linked activity. Empty nodes are hidden, not labelled, so an
adapter must filter before returning.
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
    LessonActivity,
    LessonSource,
    LessonSummary,
    Module,
    Track,
)


class NotFoundError(Exception):
    """Raised when a requested entity does not exist."""


class CurriculumRepository(Protocol):
    def list_cohorts(self) -> list[Cohort]:
        """Cohorts whose course has at least one visible track.

        Cohorts with a null course, or whose course has no usable track, are
        never returned.
        """
        ...

    def get_course(self, course_id: int) -> Course:
        """Direct lookup. Visibility is not enforced here."""
        ...

    def list_tracks(self, course_id: int) -> list[Track]:
        """Tracks whose subtree contains at least one usable lesson."""
        ...

    def counts(self) -> CurriculumCounts:
        """Counts of nodes reachable from a visible cohort. One call, not N+1.

        These counts must match what the list methods return; an adapter must
        not count rows the UI cannot navigate to.
        """
        ...

    def list_modules(self, track_id: int) -> list[Module]:
        """Modules whose subtree contains at least one usable lesson."""
        ...

    def list_chapters(self, module_id: int) -> list[Chapter]:
        """Chapters with at least one usable lesson."""
        ...

    def list_lessons(self, chapter_id: int) -> list[LessonSummary]:
        """Lessons with at least one material (Markdown, source, or activity).

        Empty lessons are never returned.
        """
        ...

    def get_lesson(self, lesson_id: int) -> Lesson:
        """Direct lookup. Visibility is not enforced here."""
        ...

    def list_lesson_activities(self, lesson_id: int) -> list[LessonActivity]:
        """Activities that actually exist for this lesson.

        Only present rows are returned; there are no placeholder activities.
        """
        ...

    def list_journeys_for_track(self, track_id: int) -> list[Journey]:
        """Journeys containing at least one visible lesson from this track.

        This is a derived relationship: the schema has no explicit
        journey-to-track link.
        """
        ...
