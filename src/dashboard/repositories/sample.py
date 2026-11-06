"""Sample repository backed by a JSON fixture.

Used for development and tests before read-only database access exists. The
fixture is synthetic; it must not be presented as real curriculum.
"""

from __future__ import annotations

import json
from pathlib import Path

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
from dashboard.repositories.base import NotFoundError


def _lesson_materials(lesson: Lesson) -> tuple[str, ...]:
    """Kinds of material a lesson carries. Empty means the lesson is empty."""
    materials = list(lesson.materials)
    if lesson.content.strip() and "reading" not in materials:
        materials.insert(0, "reading")
    return tuple(materials)


class SampleCurriculumRepository:
    def __init__(self, data: dict) -> None:
        self._tracks = self._index(data.get("tracks", []), "tracks", Track)
        self._modules = self._index(data.get("modules", []), "modules", Module)
        self._chapters = self._index(data.get("chapters", []), "chapters", Chapter)
        self._lessons = self._index(data.get("lessons", []), "lessons", Lesson)
        self._journeys = self._index(data.get("journeys", []), "journeys", Journey)
        self._courses = self._index(data.get("courses", []), "courses", Course)
        self._cohorts = self._index(data.get("cohorts", []), "cohorts", Cohort)

        self._activities_by_lesson: dict[int, list[LessonActivity]] = {}
        for item in data.get("activities", []):
            payload = dict(item)
            lesson_id = int(payload.pop("lesson_id"))
            self._activities_by_lesson.setdefault(lesson_id, []).append(
                LessonActivity(**payload)
            )

        self._validate_links()

        self._tracks_by_course: dict[int, list[Track]] = {}
        for track in self._tracks.values():
            self._tracks_by_course.setdefault(track.course_id, []).append(track)

        self._modules_by_track: dict[int, list[Module]] = {}
        for module in self._modules.values():
            self._modules_by_track.setdefault(module.track_id, []).append(module)

        self._chapters_by_module: dict[int, list[Chapter]] = {}
        for chapter in self._chapters.values():
            self._chapters_by_module.setdefault(chapter.module_id, []).append(chapter)

        self._lessons_by_chapter: dict[int, list[Lesson]] = {}
        for lesson in self._lessons.values():
            self._lessons_by_chapter.setdefault(lesson.chapter_id, []).append(lesson)

        self._visible_lessons_by_chapter: dict[int, list[Lesson]] = {}
        for lesson in self._lessons.values():
            if _lesson_materials(lesson):
                self._visible_lessons_by_chapter.setdefault(
                    lesson.chapter_id, []
                ).append(lesson)

        self._visible_chapters_by_module: dict[int, list[Chapter]] = {}
        for chapter in self._chapters.values():
            if self._visible_lessons_by_chapter.get(chapter.id):
                self._visible_chapters_by_module.setdefault(
                    chapter.module_id, []
                ).append(chapter)

        self._visible_modules_by_track: dict[int, list[Module]] = {}
        for module in self._modules.values():
            if self._visible_chapters_by_module.get(module.id):
                self._visible_modules_by_track.setdefault(
                    module.track_id, []
                ).append(module)

        self._visible_course_ids = set(self._tracks_by_course)
        self._visible_cohorts = [
            cohort
            for cohort in self._cohorts.values()
            if cohort.course_id in self._visible_course_ids
        ]
        unassigned = [
            cohort
            for cohort in self._cohorts.values()
            if cohort.course_id is None
            or cohort.course_id not in self._visible_course_ids
        ]
        by_name = sorted(unassigned, key=lambda cohort: cohort.name)
        self._unassigned_cohorts = sorted(
            by_name, key=lambda cohort: cohort.start_date, reverse=True
        )
        self._visible_courses = sorted(
            (
                course
                for course in self._courses.values()
                if any(
                    cohort.course_id == course.id
                    for cohort in self._visible_cohorts
                )
            ),
            key=lambda course: (course.name, course.id),
        )

        self._reachable_course_ids = {
            cohort.course_id
            for cohort in self._visible_cohorts
            if cohort.course_id is not None
        }
        reachable_tracks = [
            track
            for course_id in self._reachable_course_ids
            for track in self._tracks_by_course.get(course_id, [])
        ]
        reachable_modules = [
            module
            for track in reachable_tracks
            for module in self._visible_modules_by_track.get(track.id, [])
        ]
        reachable_chapters = [
            chapter
            for module in reachable_modules
            for chapter in self._visible_chapters_by_module.get(module.id, [])
        ]
        reachable_lessons = [
            lesson
            for chapter in reachable_chapters
            for lesson in self._visible_lessons_by_chapter.get(chapter.id, [])
        ]
        self._visible_counts = CurriculumCounts(
            cohorts=len(self._visible_cohorts) + len(self._unassigned_cohorts),
            courses=len(self._reachable_course_ids),
            tracks=len(reachable_tracks),
            modules=len(reachable_modules),
            chapters=len(reachable_chapters),
            lessons=len(reachable_lessons),
        )

    @classmethod
    def from_file(cls, path: str | Path) -> "SampleCurriculumRepository":
        with open(path, encoding="utf-8") as handle:
            return cls(json.load(handle))

    @staticmethod
    def _index(items: list[dict], label: str, model) -> dict[int, object]:
        indexed: dict[int, object] = {}
        for item in items:
            payload = dict(item)
            if label == "lessons":
                payload["sources"] = tuple(
                    LessonSource(**source)
                    for source in payload.get("sources", [])
                )
            entity = model(**payload)
            if entity.id in indexed:
                raise ValueError(f"duplicate id {entity.id} in {label}")
            indexed[entity.id] = entity
        return indexed

    def _validate_links(self) -> None:
        for track in self._tracks.values():
            if track.course_id not in self._courses:
                raise ValueError(
                    f"track {track.id} references missing course {track.course_id}"
                )
        for cohort in self._cohorts.values():
            if cohort.course_id is not None and cohort.course_id not in self._courses:
                raise ValueError(
                    f"cohort {cohort.id} references missing course {cohort.course_id}"
                )
        for module in self._modules.values():
            if module.track_id not in self._tracks:
                raise ValueError(f"module {module.id} references missing track {module.track_id}")
        for chapter in self._chapters.values():
            if chapter.module_id not in self._modules:
                raise ValueError(
                    f"chapter {chapter.id} references missing module {chapter.module_id}"
                )
        for lesson in self._lessons.values():
            if lesson.chapter_id not in self._chapters:
                raise ValueError(
                    f"lesson {lesson.id} references missing chapter {lesson.chapter_id}"
                )
        for journey in self._journeys.values():
            missing = [lid for lid in journey.lesson_ids if lid not in self._lessons]
            if missing:
                raise ValueError(f"journey {journey.id} references missing lessons {missing}")

    @staticmethod
    def _sorted(items: list) -> list:
        return sorted(items, key=lambda item: (item.position, item.name))

    def list_tracks(self, course_id: int) -> list[Track]:
        if course_id not in self._courses:
            raise NotFoundError(f"course {course_id} not found")
        return sorted(
            self._tracks_by_course.get(course_id, []),
            key=lambda track: track.name,
        )

    def list_courses(self) -> list[Course]:
        return list(self._visible_courses)

    def list_cohorts(self, course_id: int) -> list[Cohort]:
        if course_id not in self._courses:
            raise NotFoundError(f"course {course_id} not found")
        by_name = sorted(
            (
                cohort
                for cohort in self._visible_cohorts
                if cohort.course_id == course_id
            ),
            key=lambda cohort: cohort.name,
        )
        return sorted(
            by_name, key=lambda cohort: cohort.start_date, reverse=True
        )

    def list_unassigned_cohorts(self) -> list[Cohort]:
        return list(self._unassigned_cohorts)

    def get_course(self, course_id: int) -> Course:
        try:
            return self._courses[course_id]
        except KeyError:
            raise NotFoundError(f"course {course_id} not found") from None

    def counts(self) -> CurriculumCounts:
        return self._visible_counts

    def list_modules(self, track_id: int) -> list[Module]:
        if track_id not in self._tracks:
            raise NotFoundError(f"track {track_id} not found")
        return self._sorted(self._visible_modules_by_track.get(track_id, []))

    def list_chapters(self, module_id: int) -> list[Chapter]:
        if module_id not in self._modules:
            raise NotFoundError(f"module {module_id} not found")
        return self._sorted(self._visible_chapters_by_module.get(module_id, []))

    def list_lessons(self, chapter_id: int) -> list[LessonSummary]:
        if chapter_id not in self._chapters:
            raise NotFoundError(f"chapter {chapter_id} not found")
        return [
            LessonSummary(
                id=lesson.id,
                chapter_id=lesson.chapter_id,
                name=lesson.name,
                slug=lesson.slug,
                position=lesson.position,
                materials=_lesson_materials(lesson),
            )
            for lesson in self._sorted(
                self._visible_lessons_by_chapter.get(chapter_id, [])
            )
        ]

    def get_lesson(self, lesson_id: int) -> Lesson:
        try:
            return self._lessons[lesson_id]
        except KeyError:
            raise NotFoundError(f"lesson {lesson_id} not found") from None

    def list_lesson_activities(self, lesson_id: int) -> list[LessonActivity]:
        if lesson_id not in self._lessons:
            raise NotFoundError(f"lesson {lesson_id} not found")
        return list(self._activities_by_lesson.get(lesson_id, []))

    def list_journeys_for_track(self, track_id: int) -> list[Journey]:
        if track_id not in self._tracks:
            raise NotFoundError(f"track {track_id} not found")

        track_lesson_ids = {
            lesson.id
            for module in self._visible_modules_by_track.get(track_id, [])
            for chapter in self._visible_chapters_by_module.get(module.id, [])
            for lesson in self._visible_lessons_by_chapter.get(chapter.id, [])
        }
        if not track_lesson_ids:
            return []

        matches = [
            journey
            for journey in self._journeys.values()
            if track_lesson_ids.intersection(journey.lesson_ids)
        ]
        return sorted(matches, key=lambda journey: journey.name)
