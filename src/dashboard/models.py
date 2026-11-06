"""Domain models shared by every layer.

These describe the curriculum hierarchy: Cohort -> Course -> Track -> Module
-> Chapter -> Lesson. Journey is linked to lessons, so a journey's tracks are
derived by matching lesson ids.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Course:
    id: int
    name: str


@dataclass(frozen=True)
class Cohort:
    id: str
    name: str
    course_id: int | None
    course_type: str = ""
    start_date: str = ""


@dataclass(frozen=True)
class Track:
    id: int
    course_id: int
    name: str
    track_type: str = ""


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
    materials: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "materials", tuple(self.materials))


@dataclass(frozen=True)
class LessonSource:
    kind: str
    url: str = ""


@dataclass(frozen=True)
class LessonActivity:
    kind: str
    title: str
    url: str = ""
    detail: str = ""


@dataclass(frozen=True)
class Lesson:
    id: int
    chapter_id: int
    name: str
    content: str
    slug: str = ""
    position: int = 0
    materials: tuple[str, ...] = ()
    sources: tuple[LessonSource, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "materials", tuple(self.materials))
        object.__setattr__(self, "sources", tuple(self.sources))


@dataclass(frozen=True)
class Journey:
    id: int
    name: str
    lesson_ids: tuple[int, ...] = ()


@dataclass(frozen=True)
class LessonPath:
    cohort: Cohort
    course: Course
    track: Track
    module: Module
    chapter: Chapter
    lesson: LessonSummary


@dataclass(frozen=True)
class CurriculumCounts:
    cohorts: int
    courses: int
    tracks: int
    modules: int
    chapters: int
    lessons: int

