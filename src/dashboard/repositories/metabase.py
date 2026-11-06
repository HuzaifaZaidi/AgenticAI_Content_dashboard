"""Read-only live curriculum repository over the Metabase API.

The snapshot loads cohorts and the upper visible tree once. Lessons are loaded
per chapter on demand. Empty nodes are hidden: a lesson is usable when it has
a source column (including `notion_id`) or a linked activity and is attached
to a chapter; a chapter needs a module link; counts are reachable from a
visible cohort.
"""

from __future__ import annotations

import json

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
        self._lesson_detail_cache: dict[int, Lesson] = {}
        self._activity_cache: dict[int, list[LessonActivity]] = {}
        self._journey_cache: dict[int, list[Journey]] = {}
        self._load_snapshot()

    def _load_snapshot(self) -> None:
        cohort_rows = self._client.query(
            RR,
            "SELECT cohortId, name, courseType, startDate FROM cohort",
        )
        component_rows = self._client.query(
            STRAPI,
            "SELECT id, cohort_id, cohort_name FROM components_course_cohorts",
        )
        journey_component_rows = self._client.query(
            STRAPI,
            "SELECT entity_id, component_id FROM user_journeys_components "
            "WHERE component_type = 'course.cohort' AND field = 'cohort'",
        )
        journey_content_rows = self._client.query(
            STRAPI,
            "SELECT user_journey_id, course_content_id "
            "FROM user_journeys_learn_content_links",
        )
        alma_content_rows = self._client.query(
            STRAPI,
            "SELECT user_journey_id, course_content_id "
            "FROM user_journeys_alma_x_learn_content_links",
        )
        content_rows = self._client.query(
            STRAPI,
            "SELECT id, name, slug, track_order FROM course_contents",
        )
        track_content_rows = self._client.query(
            STRAPI,
            "SELECT track_id, course_content_id "
            "FROM tracks_learn_content_links",
        )
        track_rows = self._client.query(
            STRAPI,
            "SELECT id, name, track_type, slug, module_order FROM tracks",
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
        self._track_type = {int(row[0]): row[2] or "" for row in track_rows}
        self._track_slug = {int(row[0]): row[3] or "" for row in track_rows}
        self._track_module_order = {
            int(row[0]): row[4] or "" for row in track_rows
        }
        self._course_name = {int(row[0]): row[1] or "" for row in content_rows}
        self._course_track_order = {
            int(row[0]): row[3] or "" for row in content_rows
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
        track_content: dict[int, set[int]] = {}
        for track_id, content_id in track_content_rows:
            track_content.setdefault(int(content_id), set()).add(
                int(track_id)
            )
        self._course_tracks: dict[int, set[int]] = {}
        for content_id, track_ids in track_content.items():
            linked = {
                track_id
                for track_id in track_ids
                if track_id in self._track_name
            }
            if linked:
                self._course_tracks[content_id] = linked

        cohort_meta = {str(row[0]): row for row in cohort_rows}
        component_cohort = {
            int(row[0]): (str(row[1] or ""), row[2] or "")
            for row in component_rows
        }
        journey_components: dict[int, set[int]] = {}
        for entity_id, component_id in journey_component_rows:
            journey_components.setdefault(int(entity_id), set()).add(
                int(component_id)
            )
        journey_contents: dict[int, set[int]] = {}
        for journey_id, content_id in journey_content_rows:
            journey_contents.setdefault(int(journey_id), set()).add(
                int(content_id)
            )
        for journey_id, content_id in alma_content_rows:
            journey_contents.setdefault(int(journey_id), set()).add(
                int(content_id)
            )

        course_cohorts: dict[int, dict[str, Cohort]] = {}
        for journey_id, content_ids in journey_contents.items():
            for component_id in journey_components.get(journey_id, set()):
                cohort_id, component_name = component_cohort.get(
                    component_id, ("", "")
                )
                if not cohort_id:
                    continue
                meta = cohort_meta.get(cohort_id)
                name = (
                    (meta[1] if meta and meta[1] else component_name)
                    or cohort_id
                )
                course_type = (meta[2] if meta else "") or ""
                start_date = _date_str(meta[3]) if meta else ""
                for content_id in content_ids:
                    course_cohorts.setdefault(content_id, {}).setdefault(
                        cohort_id,
                        Cohort(
                            id=cohort_id,
                            name=name,
                            course_id=content_id,
                            course_type=course_type,
                            start_date=start_date,
                        ),
                    )

        self._courses: dict[int, Course] = {}
        self._cohorts_by_course: dict[int, list[Cohort]] = {}
        for content_id in self._course_tracks:
            if content_id not in self._course_name:
                continue
            cohorts = list(course_cohorts.get(content_id, {}).values())
            if not cohorts:
                continue
            self._courses[content_id] = Course(
                id=content_id,
                name=self._course_name[content_id] or f"Course {content_id}",
            )
            by_name = sorted(cohorts, key=lambda cohort: cohort.name)
            self._cohorts_by_course[content_id] = sorted(
                by_name,
                key=lambda cohort: cohort.start_date,
                reverse=True,
            )

        assigned_ids = {
            cohort.id
            for cohorts in self._cohorts_by_course.values()
            for cohort in cohorts
        }
        unassigned = [
            Cohort(
                id=cohort_id,
                name=row[1] or cohort_id,
                course_id=None,
                course_type=row[2] or "",
                start_date=_date_str(row[3]),
            )
            for cohort_id, row in cohort_meta.items()
            if cohort_id not in assigned_ids
        ]
        by_name = sorted(unassigned, key=lambda cohort: cohort.name)
        self._unassigned_cohorts = sorted(
            by_name, key=lambda cohort: cohort.start_date, reverse=True
        )

        self._reachable_tracks = {
            track_id
            for content_id in self._courses
            for track_id in self._course_tracks.get(content_id, set())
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
            cohorts=len(
                {
                    cohort.id
                    for cohorts in self._cohorts_by_course.values()
                    for cohort in cohorts
                }
            )
            + len(self._unassigned_cohorts),
            courses=len(self._courses),
            tracks=len(self._reachable_tracks),
            modules=len(self._reachable_modules),
            chapters=len(self._reachable_chapters),
            lessons=self._lesson_count,
        )

    def list_courses(self) -> list[Course]:
        return sorted(
            self._courses.values(),
            key=lambda course: (course.name, course.id),
        )

    def list_cohorts(self, course_id: int) -> list[Cohort]:
        if course_id not in self._courses:
            raise NotFoundError(f"course {course_id} not found")
        return list(self._cohorts_by_course[course_id])

    def list_unassigned_cohorts(self) -> list[Cohort]:
        return list(self._unassigned_cohorts)

    def get_course(self, course_id: int) -> Course:
        try:
            return self._courses[course_id]
        except KeyError:
            raise NotFoundError(f"course {course_id} not found") from None

    def list_tracks(self, course_id: int) -> list[Track]:
        if course_id not in self._courses:
            raise NotFoundError(f"course {course_id} not found")
        tracks = [
            Track(
                id=track_id,
                course_id=course_id,
                name=self._track_name.get(track_id, ""),
                track_type=self._track_type.get(track_id, ""),
            )
            for track_id in self._course_tracks.get(course_id, set())
        ]
        return _sort_by_slugs(
            tracks,
            self._course_track_order.get(course_id, ""),
            lambda track: self._track_slug.get(track.id, ""),
            lambda track: track.name,
            lambda track: track.id,
        )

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

    def _source_row(self, lesson_id: int):
        rows = self._client.query(
            STRAPI,
            "SELECT c.id, c.name, c.slug, c.content, c.video_url, "
            "c.cdn_video_url, c.html_url, c.code_url, c.gist_url, "
            "c.colab_url, c.notion_id, c.notebook_lm_link, c.discussion_url "
            f"FROM course_lessons c WHERE c.id = {int(lesson_id)}",
        )
        if not rows:
            raise NotFoundError(f"lesson {lesson_id} not found")
        return rows[0]

    def get_lesson(self, lesson_id: int) -> Lesson:
        if lesson_id in self._lesson_detail_cache:
            return self._lesson_detail_cache[lesson_id]
        row = self._source_row(lesson_id)
        (
            row_id,
            name,
            slug,
            content,
            video_url,
            cdn_video_url,
            html_url,
            code_url,
            gist_url,
            colab_url,
            notion_id,
            notebook_lm_link,
            discussion_url,
        ) = row
        materials = []
        if content and content.strip():
            materials.append("reading")
        if video_url or cdn_video_url:
            materials.append("video")
        if html_url:
            materials.append("html")
        if code_url:
            materials.append("code")
        if gist_url:
            materials.append("gist")
        if colab_url:
            materials.append("colab")
        if notebook_lm_link:
            materials.append("notebook")
        if discussion_url:
            materials.append("discussion")
        if notion_id:
            materials.append("notion")
        sources = [
            LessonSource(kind, url)
            for kind, url in (
                ("colab", colab_url),
                ("gist", gist_url),
                ("notion", notion_id),
                ("html", html_url),
            )
            if url
        ]
        lesson = Lesson(
            id=int(row_id),
            chapter_id=0,
            name=name or "",
            content=content or "",
            slug=slug or "",
            materials=tuple(materials),
            sources=tuple(sources),
        )
        self._lesson_detail_cache[lesson_id] = lesson
        return lesson

    def list_lesson_activities(self, lesson_id: int) -> list[LessonActivity]:
        if lesson_id in self._activity_cache:
            return list(self._activity_cache[lesson_id])
        row = self._source_row(lesson_id)
        (
            _row_id,
            _name,
            _slug,
            content,
            video_url,
            cdn_video_url,
            html_url,
            code_url,
            gist_url,
            colab_url,
            notion_id,
            notebook_lm_link,
            discussion_url,
        ) = row
        activities: list[LessonActivity] = []
        if content and content.strip():
            activities.append(
                LessonActivity("reading", "Reading", detail="Markdown")
            )
        if cdn_video_url and _is_http(cdn_video_url):
            activities.append(
                LessonActivity("video", "Video", url=cdn_video_url)
            )
        elif video_url:
            activities.append(
                LessonActivity("video", "Video", detail=video_url)
            )
        if html_url:
            activities.append(
                LessonActivity("html", "HTML page", detail=html_url)
            )
        if gist_url:
            activities.append(_url_activity("gist", "Gist", gist_url))
        if colab_url:
            activities.append(_url_activity("colab", "Colab notebook", colab_url))
        if notebook_lm_link:
            activities.append(
                _url_activity("notebook", "Notebook", notebook_lm_link)
            )
        if discussion_url:
            activities.append(
                _url_activity("discussion", "Discussion", discussion_url)
            )
        if code_url:
            activities.append(
                LessonActivity("code", "Code", detail=code_url)
            )
        if notion_id:
            activities.append(
                LessonActivity(
                    "notion",
                    "Notion page",
                    url="https://www.notion.so/" + _hyphenate(notion_id),
                )
            )

        for assessment_id, title, kind, minutes in self._client.query(
            STRAPI,
            "SELECT la.id, la.title, la.assessment_type, la.time_in_min "
            "FROM course_lessons_learn_assessment_links l "
            "JOIN learn_assessments la ON la.id = l.learn_assessment_id "
            f"WHERE l.course_lesson_id = {int(lesson_id)} "
            "ORDER BY la.title",
        ):
            activities.append(
                _assessment_activity(
                    int(assessment_id), title, kind, minutes,
                    self._question_count(int(assessment_id)),
                )
            )

        for name, link, description in self._client.query(
            STRAPI,
            "SELECT a.name, a.assignment_link, a.description "
            "FROM course_lessons_learn_assignment_links l "
            "JOIN learn_assignments a ON a.id = l.learn_assignment_id "
            f"WHERE l.course_lesson_id = {int(lesson_id)} "
            "ORDER BY a.name",
        ):
            activities.append(
                LessonActivity(
                    "assignment",
                    name or "",
                    url=link if _is_http(link) else "",
                    detail=description or link or "",
                )
            )

        for title, problems in self._client.query(
            STRAPI,
            "SELECT ca.title, COUNT(cp.course_problem_id) AS problems "
            "FROM course_lessons_coding_assessment_links l "
            "JOIN coding_assessments ca ON ca.id = l.coding_assessment_id "
            "LEFT JOIN course_problems_coding_assessment_links cp "
            "ON cp.coding_assessment_id = ca.id "
            f"WHERE l.course_lesson_id = {int(lesson_id)} "
            "GROUP BY ca.title ORDER BY ca.title",
        ):
            detail = f"coding test · {int(problems)} problems"
            activities.append(LessonActivity("coding", title or "", detail=detail))

        for name, description in self._client.query(
            STRAPI,
            "SELECT p.name, p.description "
            "FROM course_lessons_learn_project_links l "
            "JOIN learn_projects p ON p.id = l.learn_project_id "
            f"WHERE l.course_lesson_id = {int(lesson_id)} "
            "ORDER BY p.name",
        ):
            activities.append(
                LessonActivity("project", name or "", detail=description or "")
            )

        for assessment_id, title, kind, minutes in self._client.query(
            STRAPI,
            "SELECT la.id, la.title, la.assessment_type, la.time_in_min "
            "FROM course_lessons_peer_review_assessment_links l "
            "JOIN learn_assessments la ON la.id = l.learn_assessment_id "
            f"WHERE l.course_lesson_id = {int(lesson_id)} "
            "ORDER BY la.title",
        ):
            detail = " · ".join(
                part
                for part in (
                    "peer review",
                    kind or "",
                    f"{minutes} min" if minutes else "",
                )
                if part
            )
            activities.append(
                LessonActivity("peer_review", title or "", detail=detail)
            )

        self._activity_cache[lesson_id] = activities
        return list(activities)

    def _question_count(self, assessment_id: int) -> int | None:
        rows = self._client.query(
            STRAPI,
            "SELECT c.assessment_id FROM learn_assessments_components lac "
            "JOIN components_course_brillium_configs c "
            "ON c.id = lac.component_id "
            f"WHERE lac.entity_id = {int(assessment_id)} "
            "AND lac.component_type = 'course.brillium-config' LIMIT 1",
        )
        if not rows or not rows[0][0]:
            return None
        brillium = str(rows[0][0]).replace("'", "''")
        details = self._client.query(
            RR,
            "SELECT questionData FROM assessment_details "
            f"WHERE assessmentId = '{brillium}' LIMIT 1",
        )
        if not details:
            return None
        data = details[0][0]
        for _ in range(3):
            if not isinstance(data, str):
                break
            try:
                data = json.loads(data)
            except json.JSONDecodeError:
                return None
        return len(data) if isinstance(data, list) else None

    def list_journeys_for_track(self, track_id: int) -> list[Journey]:
        if track_id not in self._track_name:
            raise NotFoundError(f"track {track_id} not found")
        if track_id in self._journey_cache:
            return list(self._journey_cache[track_id])
        rows = self._client.query(
            STRAPI,
            "SELECT DISTINCT j.id, j.goal_type, j.plan_type FROM user_journeys j "
            "JOIN user_journeys_locked_learn_lessons_links jl "
            "ON jl.user_journey_id = j.id "
            f"JOIN ({USABLE}) u ON u.lesson_id = jl.course_lesson_id "
            "JOIN course_lessons_learn_chapter_links lc "
            "ON lc.course_lesson_id = u.lesson_id "
            "JOIN learn_chapters_learn_module_links cm "
            "ON cm.learn_chapter_id = lc.learn_chapter_id "
            "JOIN course_modules_learn_tracks_links mt "
            "ON mt.course_module_id = cm.course_module_id "
            f"WHERE mt.track_id = {int(track_id)} "
            "ORDER BY j.goal_type, j.plan_type, j.id",
        )
        journeys = [
            Journey(
                id=int(row[0]),
                name=_journey_label(row[1], row[2], int(row[0])),
            )
            for row in rows
        ]
        self._journey_cache[track_id] = journeys
        return list(journeys)


def _journey_label(
    goal_type: str | None, plan_type: str | None, journey_id: int
) -> str:
    """Journeys have no name column; label them by their access rule."""
    parts = [part for part in (goal_type, plan_type) if part]
    label = " · ".join(parts) if parts else "Journey"
    return f"{label} (#{journey_id})"


def _is_http(value: str | None) -> bool:
    return bool(value) and value.startswith(("http://", "https://"))


def _hyphenate(page_id: str) -> str:
    raw = page_id.replace("-", "")
    if len(raw) != 32:
        return page_id
    return (
        f"{raw[0:8]}-{raw[8:12]}-{raw[12:16]}-{raw[16:20]}-{raw[20:32]}"
    )


def _url_activity(kind: str, title: str, value: str) -> LessonActivity:
    if _is_http(value):
        return LessonActivity(kind, title, url=value)
    return LessonActivity(kind, title, detail=value)


def _assessment_activity(
    assessment_id: int,
    title: str,
    kind: str,
    minutes: int | None,
    questions: int | None,
) -> LessonActivity:
    detail = " · ".join(
        part
        for part in (
            kind or "quiz",
            f"{minutes} min" if minutes else "",
            f"{questions} questions" if questions else "",
        )
        if part
    )
    return LessonActivity("quiz", title or "", detail=detail)
