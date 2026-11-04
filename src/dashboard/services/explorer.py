"""Explorer service: selection logic kept out of Streamlit.

The UI only renders; these functions can be tested without a browser.
"""

from __future__ import annotations

from dashboard.models import (
    Chapter,
    CurriculumCounts,
    Journey,
    Lesson,
    LessonSummary,
    Module,
    Track,
)
from dashboard.repositories.base import CurriculumRepository


class ExplorerService:
    def __init__(self, repository: CurriculumRepository) -> None:
        self._repo = repository

    def list_tracks(self) -> list[Track]:
        return self._repo.list_tracks()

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

    def journeys_for_track(self, track_id: int) -> list[Journey]:
        """Derived journeys for a track. Empty means none, not an error."""
        return self._repo.list_journeys_for_track(track_id)

    @staticmethod
    def breadcrumb(track: Track, module: Module | None, chapter: Chapter | None) -> str:
        parts = [track.name]
        if module is not None:
            parts.append(module.name)
        if chapter is not None:
            parts.append(chapter.name)
        return " / ".join(parts)
