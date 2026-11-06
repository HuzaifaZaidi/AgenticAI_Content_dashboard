"""Repository contract for curriculum data.

The UI and services depend on this Protocol, never on a concrete source.
`SampleCurriculumRepository` implements it today; a MySQL implementation will
satisfy the same contract later.

Visibility invariant: modules, chapters, and lessons are returned only when
their subtree contains a usable lesson. A lesson is usable when it has
Markdown, a source link, or a linked activity. Empty modules, chapters, and
lessons are hidden, not labelled. Tracks are the exception: every track linked
to the selected course content is returned, even when it has no authored
lesson, and the UI labels it as a leaf (D-033).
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
    def list_courses(self) -> list[Course]:
        """Courses with a linked track and at least one linked cohort.

        The linked track may contain no authored lesson (D-033).

        A course is a ``course_contents`` row. The business ``courses`` table
        has no verified mapping and is never used for navigation.
        """
        ...

    def list_cohorts(self, course_id: int) -> list[Cohort]:
        """Cohorts linked to this course through the journey chain.

        The verified chain is
        ``components_course_cohorts`` -> ``user_journeys_components`` ->
        ``user_journeys``. Cohorts the selected course cannot reach are never
        returned. An unknown ``course_id`` raises ``NotFoundError``.
        """
        ...

    def list_unassigned_cohorts(self) -> list[Cohort]:
        """Cohorts with no verified link to a course content.

        These are real cohorts that the journey -> content chain cannot place
        under any course. The UI shows them in a separate group so they are
        not silently lost. Their ``course_id`` is ``None``.
        """
        ...

    def get_course(self, course_id: int) -> Course:
        """Direct lookup. Visibility is not enforced here."""
        ...

    def list_tracks(self, course_id: int) -> list[Track]:
        """Tracks linked to this exact course content, in ``track_order``.

        Only tracks from ``tracks_learn_content_links`` are returned; tracks
        are never grouped by ``master_track_name`` or deduplicated by name.
        A linked track is returned even when it has no authored lesson.
        """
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
