"""Read-only live curriculum repository over the Metabase API.

The snapshot loads cohorts and the upper visible tree once. Lessons are loaded
per chapter on demand. Empty nodes are hidden: a lesson is usable when it has
a source column (including `notion_id`) or a linked activity and is attached
to a chapter; a chapter needs a module link; counts are reachable from a
visible cohort.
"""

from __future__ import annotations

from dashboard.models import (
    Chapter,
    Cohort,
    Course,
    CurriculumCounts,
    LessonSummary,
    Module,
    Track,
)
from dashboard.repositories.base import NotFoundError
from dashboard.repositories.metabase_client import MetabaseClient

RR = 2
STRAPI = 79

SOURCE_COLUMNS = (
    "content",
    "video_url",
    "cdn_video_url",
    "html_url",
    "code_url",
    "gist_url",
    "colab_url",
    "notebook_lm_link",
    "discussion_url",
    "notion_id",
)

ACTIVITY_TABLES = (
    "course_lessons_learn_assessment_links",
    "course_lessons_learn_assignment_links",
    "course_lessons_coding_assessment_links",
    "course_lessons_learn_project_links",
    "course_lessons_peer_review_assessment_links",
)

SOURCE = " OR ".join(
    f"({column} IS NOT NULL AND {column} <> '')" for column in SOURCE_COLUMNS
)

USABLE = f"""
SELECT id AS lesson_id FROM course_lessons WHERE {SOURCE}
UNION SELECT course_lesson_id FROM course_lessons_learn_assessment_links
UNION SELECT course_lesson_id FROM course_lessons_learn_assignment_links
UNION SELECT course_lesson_id FROM course_lessons_coding_assessment_links
UNION SELECT course_lesson_id FROM course_lessons_learn_project_links
UNION SELECT course_lesson_id FROM course_lessons_peer_review_assessment_links
"""


def _material_condition(alias: str) -> str:
    parts = [
        f"({alias}.{column} IS NOT NULL AND {alias}.{column} <> '')"
        for column in SOURCE_COLUMNS
    ]
    parts.extend(
        f"EXISTS (SELECT 1 FROM {table} x "
        f"WHERE x.course_lesson_id = {alias}.id)"
        for table in ACTIVITY_TABLES
    )
    return "(" + " OR ".join(parts) + ")"


def _date_str(value) -> str:
    if value is None:
        return ""
    text = str(value)
    return text[:10] if len(text) >= 10 else text


def _order_map(order_text: str | None) -> dict[str, int]:
    return {
        slug.strip(): index
        for index, slug in enumerate((order_text or "").splitlines())
        if slug.strip()
    }


def _sort_by_slugs(items, order_text, slug_of, name_of, id_of):
    order = _order_map(order_text)
    return sorted(
        items,
        key=lambda item: (
            order.get(slug_of(item), len(order)),
            name_of(item),
            id_of(item),
        ),
    )


class MetabaseCurriculumRepository:
    def __init__(self, client: MetabaseClient) -> None:
        self._client = client
        self._lesson_cache: dict[int, list[LessonSummary]] = {}
        self._load_snapshot()

    def _load_snapshot(self) -> None:
        cohort_rows = self._client.query(
            RR,
            "SELECT cohortId, name, courseId, courseType, startDate "
            "FROM cohort WHERE courseId IS NOT NULL",
        )
        track_rows = self._client.query(
            STRAPI,
            "SELECT id, name, master_track_name, track_type, module_order "
            "FROM tracks",
        )
        module_rows = self._client.query(
            STRAPI,
            "SELECT id, name, slug, chapter_order FROM course_modules",
        )
        module_track_rows = self._client.query(
            STRAPI,
            "SELECT course_module_id, track_id "
            "FROM course_modules_learn_tracks_links",
        )
        chapter_module_rows = self._client.query(
            STRAPI,
            "SELECT learn_chapter_id, course_module_id "
            "FROM learn_chapters_learn_module_links",
        )
        visible_chapter_rows = self._client.query(
            STRAPI,
            "SELECT DISTINCT l.learn_chapter_id "
            "FROM course_lessons_learn_chapter_links l "
            f"JOIN ({USABLE}) u ON u.lesson_id = l.course_lesson_id",
        )
        visible_chapter_ids = {int(row[0]) for row in visible_chapter_rows}
        chapter_rows = []
        if visible_chapter_ids:
            id_list = ",".join(str(value) for value in sorted(visible_chapter_ids))
            chapter_rows = self._client.query(
                STRAPI,
                "SELECT id, name, slug, lesson_order FROM learn_chapters "
                f"WHERE id IN ({id_list})",
            )

        self._track_name = {int(row[0]): row[1] or "" for row in track_rows}
        self._track_master_raw = {
            int(row[0]): row[2] or "" for row in track_rows
        }
        self._track_master = {
            int(row[0]): (row[2] or row[1] or "") for row in track_rows
        }
        self._track_type = {int(row[0]): row[3] or "" for row in track_rows}
        self._track_module_order = {
            int(row[0]): row[4] or "" for row in track_rows
        }
        self._module_name = {int(row[0]): row[1] or "" for row in module_rows}
        self._module_slug = {int(row[0]): row[2] or "" for row in module_rows}
        self._module_chapter_order = {
            int(row[0]): row[3] or "" for row in module_rows
        }
        self._chapter_name = {int(row[0]): row[1] or "" for row in chapter_rows}
        self._chapter_slug = {int(row[0]): row[2] or "" for row in chapter_rows}
        self._chapter_lesson_order = {
            int(row[0]): row[3] or "" for row in chapter_rows
        }

        self._module_tracks: dict[int, set[int]] = {}
        for module_id, track_id in module_track_rows:
            self._module_tracks.setdefault(int(module_id), set()).add(
                int(track_id)
            )
        self._chapter_module = {
            int(row[0]): int(row[1]) for row in chapter_module_rows
        }

        self._visible_chapters = {
            chapter_id
            for chapter_id in visible_chapter_ids
            if chapter_id in self._chapter_module
        }
        self._visible_modules = {
            self._chapter_module[chapter_id]
            for chapter_id in self._visible_chapters
        }
        self._visible_tracks = {
            track_id
            for module_id in self._visible_modules
            for track_id in self._module_tracks.get(module_id, set())
            if self._track_master_raw.get(track_id)
        }
        self._visible_masters = {
            self._track_master[track_id] for track_id in self._visible_tracks
        }

        self._cohorts = []
        for row in cohort_rows:
            cohort_id, name, course_id, course_type, start_date = row
            course_id = int(course_id)
            if not self._track_master_raw.get(course_id):
                continue
            if self._track_master.get(course_id) not in self._visible_masters:
                continue
            self._cohorts.append(
                Cohort(
                    id=str(cohort_id),
                    name=name or "",
                    course_id=course_id,
                    course_type=course_type or "",
                    start_date=_date_str(start_date),
                )
            )
        self._cohorts.sort(key=lambda cohort: cohort.name)
        self._cohorts.sort(
            key=lambda cohort: cohort.start_date, reverse=True
        )

        self._reachable_masters = {
            self._track_master[cohort.course_id]
            for cohort in self._cohorts
            if cohort.course_id is not None
        }
        self._reachable_tracks = {
            track_id
            for track_id in self._visible_tracks
            if self._track_master[track_id] in self._reachable_masters
        }
        self._reachable_modules = {
            module_id
            for module_id in self._visible_modules
            if self._module_tracks.get(module_id, set())
            & self._reachable_tracks
        }
        self._reachable_chapters = {
            chapter_id
            for chapter_id in self._visible_chapters
            if self._chapter_module[chapter_id] in self._reachable_modules
        }

        self._lesson_count = 0
        if self._reachable_tracks:
            track_ids = ",".join(
                str(value) for value in sorted(self._reachable_tracks)
            )
            count_rows = self._client.query(
                STRAPI,
                "SELECT COUNT(DISTINCT u.lesson_id) AS n "
                f"FROM ({USABLE}) u "
                "JOIN course_lessons_learn_chapter_links l "
                "ON l.course_lesson_id = u.lesson_id "
                "JOIN learn_chapters_learn_module_links cm "
                "ON cm.learn_chapter_id = l.learn_chapter_id "
                "JOIN course_modules_learn_tracks_links mt "
                "ON mt.course_module_id = cm.course_module_id "
                f"WHERE mt.track_id IN ({track_ids})",
            )
            self._lesson_count = int(count_rows[0][0]) if count_rows else 0

        self._modules_by_track: dict[int, list[int]] = {}
        for module_id in self._visible_modules:
            for track_id in self._module_tracks.get(module_id, set()):
                self._modules_by_track.setdefault(track_id, []).append(module_id)

        self._chapters_by_module: dict[int, list[int]] = {}
        for chapter_id in self._visible_chapters:
            self._chapters_by_module.setdefault(
                self._chapter_module[chapter_id], []
            ).append(chapter_id)

        self._counts = CurriculumCounts(
            cohorts=len(self._cohorts),
            courses=len(self._reachable_masters),
            tracks=len(self._reachable_tracks),
            modules=len(self._reachable_modules),
            chapters=len(self._reachable_chapters),
            lessons=self._lesson_count,
        )

    def list_cohorts(self) -> list[Cohort]:
        return list(self._cohorts)

    def get_course(self, course_id: int) -> Course:
        master = self._track_master.get(course_id)
        if master is None:
            raise NotFoundError(f"course {course_id} not found")
        return Course(id=course_id, name=master)

    def list_tracks(self, course_id: int) -> list[Track]:
        master = self._track_master.get(course_id)
        if master is None:
            raise NotFoundError(f"course {course_id} not found")
        tracks = [
            Track(
                id=track_id,
                course_id=course_id,
                name=self._track_name.get(track_id, ""),
                track_type=self._track_type.get(track_id, ""),
            )
            for track_id in self._visible_tracks
            if self._track_master.get(track_id) == master
        ]
        return sorted(tracks, key=lambda track: (track.name, track.id))

    def counts(self) -> CurriculumCounts:
        return self._counts

    def list_modules(self, track_id: int) -> list[Module]:
        if track_id not in self._track_name:
            raise NotFoundError(f"track {track_id} not found")
        modules = [
            Module(
                id=module_id,
                track_id=track_id,
                name=self._module_name.get(module_id, ""),
            )
            for module_id in self._modules_by_track.get(track_id, [])
        ]
        return _sort_by_slugs(
            modules,
            self._track_module_order.get(track_id, ""),
            lambda module: self._module_slug.get(module.id, ""),
            lambda module: module.name,
            lambda module: module.id,
        )

    def list_chapters(self, module_id: int) -> list[Chapter]:
        if module_id not in self._module_name:
            raise NotFoundError(f"module {module_id} not found")
        chapters = [
            Chapter(
                id=chapter_id,
                module_id=module_id,
                name=self._chapter_name.get(chapter_id, ""),
            )
            for chapter_id in self._chapters_by_module.get(module_id, [])
        ]
        return _sort_by_slugs(
            chapters,
            self._module_chapter_order.get(module_id, ""),
            lambda chapter: self._chapter_slug.get(chapter.id, ""),
            lambda chapter: chapter.name,
            lambda chapter: chapter.id,
        )

    def list_lessons(self, chapter_id: int) -> list[LessonSummary]:
        if chapter_id not in self._chapter_name:
            raise NotFoundError(f"chapter {chapter_id} not found")
        if chapter_id in self._lesson_cache:
            return self._lesson_cache[chapter_id]
        rows = self._client.query(
            STRAPI,
            "SELECT c.id, c.name, c.slug FROM course_lessons c "
            "JOIN course_lessons_learn_chapter_links l "
            "ON l.course_lesson_id = c.id "
            f"WHERE l.learn_chapter_id = {int(chapter_id)} "
            f"AND {_material_condition('c')} "
            "ORDER BY c.name",
        )
        lessons = [
            LessonSummary(
                id=int(row[0]),
                chapter_id=chapter_id,
                name=row[1] or "",
                slug=row[2] or "",
            )
            for row in rows
        ]
        lessons = _sort_by_slugs(
            lessons,
            self._chapter_lesson_order.get(chapter_id, ""),
            lambda lesson: lesson.slug,
            lambda lesson: lesson.name,
            lambda lesson: lesson.id,
        )
        self._lesson_cache[chapter_id] = lessons
        return lessons
