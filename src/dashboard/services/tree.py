"""Lazy branch loading for the curriculum tree.

The UI calls one method per level. A level returns children only when its
parent node is open, so collapsed branches never touch the repository.
"""

from __future__ import annotations

from dashboard.models import Chapter, LessonSummary, Module, Track
from dashboard.services.explorer import ExplorerService


class TreeLoader:
    def __init__(self, service: ExplorerService) -> None:
        self._service = service

    def tracks(self, course_id: int) -> list[Track]:
        return self._service.list_tracks(course_id)

    def modules(self, track_id: int, expanded: set[str]) -> list[Module]:
        if f"track:{track_id}" not in expanded:
            return []
        return self._service.list_modules(track_id)

    def chapters(self, module_id: int, expanded: set[str]) -> list[Chapter]:
        if f"module:{module_id}" not in expanded:
            return []
        return self._service.list_chapters(module_id)

    def lessons(self, chapter_id: int, expanded: set[str]) -> list[LessonSummary]:
        if f"chapter:{chapter_id}" not in expanded:
            return []
        return self._service.list_lessons(chapter_id)
