"""Domain models shared by every layer.

These describe the curriculum hierarchy we verified in the Strapi schema:
Track -> Module -> Chapter -> Lesson. Journey is linked to lessons, so a
journey's tracks are derived by matching lesson ids.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Track:
    id: int
    name: str


@dataclass(frozen=True)
class Module:
    id: int
    track_id: int
    name: str
    position: int = 0


@dataclass(frozen=True)
class Chapter:
    id: int
    module_id: int
    name: str
    position: int = 0


@dataclass(frozen=True)
class LessonSummary:
    id: int
    chapter_id: int
    name: str
    slug: str = ""
    position: int = 0


@dataclass(frozen=True)
class Lesson:
    id: int
    chapter_id: int
    name: str
    content: str
    slug: str = ""
    position: int = 0


@dataclass(frozen=True)
class Journey:
    id: int
    name: str
    lesson_ids: tuple[int, ...] = ()


@dataclass(frozen=True)
class CurriculumCounts:
    tracks: int
    modules: int
    chapters: int
    lessons: int

