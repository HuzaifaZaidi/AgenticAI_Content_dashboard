"""Cohort-first curriculum page.

The tree is built from buttons. Expansion and selection live in session state.
Only open branches are fetched, through TreeLoader.
"""

from __future__ import annotations

from collections import Counter

import streamlit as st
import streamlit.components.v1 as components

from dashboard.ai.provider import AIProvider
from dashboard.config import load_settings
from dashboard.models import (
    Chapter,
    Cohort,
    Course,
    LessonPath,
    LessonSummary,
    Module,
    Track,
)
from dashboard.services.explorer import ExplorerService
from dashboard.services.export_service import (
    build_lesson_html,
    build_quiz_workbook,
    safe_filename,
)
from dashboard.services.lesson_generator import GenerationError, generate_lesson
from dashboard.services.quiz_generator import QuizGenerationError, generate_quiz
from dashboard.services.sources import SourceResolver
from dashboard.services.tree import TreeLoader
from dashboard.storage.db import GenerationStore

COHORT_KEY_PREFIX = "filter_cohort"
COURSE_KEY = "filter_course"
FIND_COHORT_KEY = "find_cohort"
LAST_FIND_KEY = "last_find_cohort"
CLEAR_FIND_KEY = "clear_find_cohort"
EXPANDED_KEY = "expanded_nodes"
SELECTED_KEY = "selected_lesson_path"
ACTIVE_COHORT_KEY = "active_cohort_id"
ACTIVE_COURSE_KEY = "active_course_id"
UNASSIGNED_COURSE_ID = 0
UNASSIGNED_COURSE = Course(
    id=UNASSIGNED_COURSE_ID,
    name="Cohorts without a verified curriculum",
)
COHORT_PLACEHOLDER = "— choose a cohort —"
CUSTOM_QUESTION_COUNT = "Custom"


def _cohort_key(course_id: int) -> str:
    """Course-specific widget key: a course switch creates a fresh widget."""
    return f"{COHORT_KEY_PREFIX}_{course_id}"


def _indented_button(
    depth: int,
    key: str,
    label: str,
    *,
    icon: str,
    primary: bool = False,
) -> bool:
    widths = [depth * 0.6, 10 - depth * 0.6] if depth else None
    if widths is None:
        return st.button(
            label,
            key=key,
            icon=icon,
            type="primary" if primary else "secondary",
            use_container_width=True,
        )
    _, content = st.columns(widths)
    with content:
        return st.button(
            label,
            key=key,
            icon=icon,
            type="primary" if primary else "secondary",
            use_container_width=True,
        )


def _course_labels(courses: list[Course]) -> dict[int, str]:
    counts = Counter(course.name for course in courses)
    return {
        course.id: (
            course.name
            if counts[course.name] == 1
            else f"{course.name} · #{course.id}"
        )
        for course in courses
    }


def _find_labels(
    pairs: list[tuple[Course, Cohort]],
) -> dict[tuple[Course, Cohort], str]:
    cohort_counts = Counter(cohort.name for _course, cohort in pairs)
    course_counts = Counter(course.name for course, _cohort in pairs)
    labels: dict[tuple[Course, Cohort], str] = {}
    for course, cohort in pairs:
        base = cohort.name or f"Cohort {cohort.id[:8]}"
        label = f"{base} — {course.name}"
        if course_counts[course.name] > 1:
            label += f" · course #{course.id}"
        if cohort_counts[cohort.name] > 1:
            label += f" (#{cohort.id[:8]})"
        labels[(course, cohort)] = label
    return labels


def _track_labels(tracks: list[Track]) -> dict[int, str]:
    counts = Counter(track.name for track in tracks)
    labels: dict[int, str] = {}
    for track in tracks:
        base = track.name or f"Track #{track.id}"
        if counts[track.name] == 1:
            labels[track.id] = base
            continue
        parts = [base]
        if track.track_type:
            parts.append(track.track_type)
        parts.append(f"#{track.id}")
        labels[track.id] = " · ".join(parts)
    return labels


def _resolve_question_count(mode: int | str, custom: int) -> int:
    """Use the custom value only when the dropdown says Custom."""
    return int(custom) if mode == CUSTOM_QUESTION_COUNT else int(mode)


def render_quiz(doc) -> None:
    for number, question in enumerate(doc.questions, start=1):
        with st.expander(f"Q{number}. {question.question}", expanded=number == 1):
            for index, option in enumerate(question.options):
                st.markdown(f"{chr(65 + index)}. {option}")
            correct_letter = chr(65 + question.correct_index)
            st.success(
                f"Correct: {correct_letter}. "
                f"{question.options[question.correct_index]}"
            )
            st.caption(f"If correct: {question.correct_explanation}")
            if (
                question.incorrect_explanation.strip()
                != question.correct_explanation.strip()
            ):
                st.caption(f"If incorrect: {question.incorrect_explanation}")
            st.caption(f"Difficulty: {question.difficulty}")


def _resolve_source(service: ExplorerService, resolver: SourceResolver, lesson_id: int):
    """Load and resolve a lesson's source only when generation is requested.

    Successful resolutions are cached for the session so repeated clicks do not
    refetch Notion or HTML pages.
    """
    cache = st.session_state.setdefault("resolved_sources", {})
    if lesson_id in cache:
        return cache[lesson_id]

    lesson = service.get_lesson(lesson_id)
    activities = service.list_lesson_activities(lesson_id)
    resolved = resolver.resolve(lesson, activities)
    if resolved is not None and resolved.text.strip() and resolved.published:
        cache[lesson_id] = (lesson, resolved)
    return lesson, resolved


def _toggle_row(depth: int, node: str, key: str, label: str) -> bool:
    expanded = set(st.session_state.get(EXPANDED_KEY, set()))
    is_open = node in expanded
    arrow = "▾" if is_open else "▸"
    clicked = _indented_button(
        depth,
        key,
        f"{arrow} {label}",
        icon=":material/folder_open:" if is_open else ":material/folder:",
    )
    if clicked:
        if is_open:
            expanded.discard(node)
        else:
            expanded.add(node)
        st.session_state[EXPANDED_KEY] = expanded
        st.rerun()
    return is_open


def _lesson_row(
    cohort: Cohort,
    course: Course,
    track: Track,
    module: Module,
    chapter: Chapter,
    lesson: LessonSummary,
) -> None:
    selected = st.session_state.get(SELECTED_KEY)
    is_selected = selected is not None and selected.lesson.id == lesson.id
    clicked = _indented_button(
        4,
        f"tree_lesson_{track.id}_{module.id}_{chapter.id}_{lesson.id}",
        f"{lesson.name} · #{lesson.id}",
        icon=":material/description:",
        primary=is_selected,
    )
    if clicked:
        st.session_state[SELECTED_KEY] = LessonPath(
            cohort=cohort,
            course=course,
            track=track,
            module=module,
            chapter=chapter,
            lesson=lesson,
        )
        st.rerun()


def render_tree(
    service: ExplorerService, loader: TreeLoader, cohort: Cohort
) -> None:
    if cohort.course_id is None:
        return

    course = service.get_course(cohort.course_id)
    st.markdown(f"**📁 {course.name}**")
    st.caption("Tracks linked to this curriculum (course_contents).")

    expanded = st.session_state.get(EXPANDED_KEY, set())
    tracks = loader.tracks(course.id)
    track_labels = _track_labels(tracks)

    for track in tracks:
        if not _toggle_row(
            1,
            f"track:{track.id}",
            f"tree_track_{track.id}",
            track_labels[track.id],
        ):
            continue

        modules = loader.modules(track.id, expanded)
        if f"track:{track.id}" in expanded and not modules:
            st.caption("No authored lessons yet.")
        for module in modules:
            if not _toggle_row(
                2,
                f"module:{module.id}",
                f"tree_module_{track.id}_{module.id}",
                module.name,
            ):
                continue

            chapters = loader.chapters(module.id, expanded)
            for chapter in chapters:
                if not _toggle_row(
                    3,
                    f"chapter:{chapter.id}",
                    f"tree_chapter_{track.id}_{module.id}_{chapter.id}",
                    chapter.name,
                ):
                    continue

                lessons = loader.lessons(chapter.id, expanded)
                for lesson in lessons:
                    _lesson_row(
                        cohort, course, track, module, chapter, lesson
                    )

        journeys = service.journeys_for_track(track.id)
        if journeys:
            st.caption(
                "Journeys (derived from lesson links): "
                + " · ".join(journey.name for journey in journeys)
            )


def _load_activities(service: ExplorerService, lesson_id: int):
    """Activity metadata only: name and link, never lesson content."""
    cache = st.session_state.setdefault("lesson_activities", {})
    if lesson_id not in cache:
        try:
            cache[lesson_id] = service.list_lesson_activities(lesson_id)
        except Exception as exc:
            cache[lesson_id] = []
            st.caption(f"Could not load activities: {exc}")
    return cache[lesson_id]


def render_activities(activities) -> None:
    st.markdown("**Activities**")
    if not activities:
        st.caption("No activities linked to this lesson.")
        return
    rows = [
        {"Activity": activity.title or activity.kind, "Link": activity.url or ""}
        for activity in activities
    ]
    st.dataframe(
        rows,
        hide_index=True,
        use_container_width=True,
        column_config={
            "Link": st.column_config.LinkColumn("Link", display_text="Open")
        },
    )


def _save_generation(store, *, lesson, kind, result, source_kind):
    try:
        return store.save_generation(
            lesson_id=lesson.id,
            lesson_name=lesson.name,
            kind=kind,
            prompt_version=result.prompt_version,
            model=result.model,
            source_kind=source_kind,
            tokens_in=result.tokens_in,
            tokens_out=result.tokens_out,
            output_json=result.doc.model_dump_json(),
        )
    except Exception as exc:
        st.warning(f"Generated, but could not save to history: {exc}")
        return None


def render_generation_panel(
    service: ExplorerService,
    provider: AIProvider | None,
    path: LessonPath | None,
    resolver: SourceResolver,
    store: GenerationStore,
) -> None:
    st.subheader("Generate Content for Lesson")

    if provider is None:
        st.warning(
            "Set your DeepSeek API key in Settings before generating. "
            "Your key is used only for your session."
        )

    if path is None:
        st.info("Select a lesson from the tree.")
        return

    lesson = path.lesson
    with st.container(border=True):
        st.markdown(f"**{lesson.name}**")
        st.caption(
            service.breadcrumb(
                cohort=path.cohort,
                course=path.course,
                track=path.track,
                module=path.module,
                chapter=path.chapter,
            )
        )
        st.caption(f"Strapi lesson ID: {lesson.id}")

    render_activities(_load_activities(service, lesson.id))

    st.markdown("**What do you want to generate?**")
    left, right = st.columns(2)
    generate_html = left.checkbox(
        "HTML Lesson (Learning Material)", value=True, key="option_html"
    )
    generate_quiz_selected = right.checkbox(
        "MCQ Quiz", value=True, key="option_quiz"
    )

    questions_col, difficulty_col, button_col = st.columns([1, 1, 1.2])
    question_mode = questions_col.selectbox(
        "Number of Questions",
        [5, 8, 10, CUSTOM_QUESTION_COUNT],
        index=1,
        key="option_questions",
    )
    custom_count = 8
    if question_mode == CUSTOM_QUESTION_COUNT:
        custom_count = questions_col.number_input(
            "Custom number of questions",
            min_value=1,
            max_value=20,
            value=8,
            step=1,
            key="option_questions_custom",
        )
    question_count = _resolve_question_count(question_mode, custom_count)
    difficulty_label = difficulty_col.selectbox(
        "Difficulty Level",
        ["Beginner", "Intermediate", "Advanced", "Mixed"],
        index=3,
        key="option_difficulty",
    )
    button_col.write("")
    can_generate = provider is not None
    clicked = button_col.button(
        "Generate Content",
        type="primary",
        disabled=not can_generate,
        key="generate_button",
    )
    if clicked:
        if not generate_html and not generate_quiz_selected:
            st.info("Select HTML, quiz, or both.")
        else:
            with st.spinner("Loading source..."):
                try:
                    source, resolved = _resolve_source(service, resolver, lesson.id)
                except Exception as exc:
                    st.error(f"Could not load the lesson source: {exc}")
                else:
                    if resolved is None:
                        st.error("This lesson has no usable source.")
                    elif not resolved.published:
                        st.error(
                            "This Notion page is not published; "
                            "generation is unavailable."
                        )
                    elif not resolved.text.strip():
                        st.error("This lesson has no usable source.")
                    else:
                        st.session_state.pop("generated_lesson", None)
                        st.session_state.pop("generated_quiz", None)

                        if generate_html:
                            with st.spinner("Generating lesson..."):
                                try:
                                    result = generate_lesson(
                                        provider,
                                        source,
                                        track_name=path.track.name,
                                        module_name=path.module.name,
                                        chapter_name=path.chapter.name,
                                        source_text=resolved.text,
                                    )
                                except GenerationError as exc:
                                    st.error(str(exc))
                                else:
                                    generation_id = _save_generation(
                                        store,
                                        lesson=lesson,
                                        kind="lesson",
                                        result=result,
                                        source_kind=resolved.kind,
                                    )
                                    st.session_state["generated_lesson"] = {
                                        "lesson_id": lesson.id,
                                        "result": result,
                                        "source_kind": resolved.kind,
                                        "generation_id": generation_id,
                                    }

                        if generate_quiz_selected:
                            with st.spinner("Generating quiz..."):
                                try:
                                    quiz = generate_quiz(
                                        provider,
                                        source,
                                        track_name=path.track.name,
                                        module_name=path.module.name,
                                        chapter_name=path.chapter.name,
                                        source_text=resolved.text,
                                        question_count=question_count,
                                        difficulty=difficulty_label.lower(),
                                    )
                                except QuizGenerationError as exc:
                                    st.error(str(exc))
                                else:
                                    generation_id = _save_generation(
                                        store,
                                        lesson=lesson,
                                        kind="quiz",
                                        result=quiz,
                                        source_kind=resolved.kind,
                                    )
                                    st.session_state["generated_quiz"] = {
                                        "lesson_id": lesson.id,
                                        "result": quiz,
                                        "source_kind": resolved.kind,
                                        "generation_id": generation_id,
                                    }

    html_tab, quiz_tab = st.tabs(["Generated HTML", "Generated Quiz"])

    with html_tab:
        generated = st.session_state.get("generated_lesson")
        html_export = ""
        if generated and generated["lesson_id"] == lesson.id:
            result = generated["result"]
            st.caption(
                f"{result.model} · {result.prompt_version} · "
                f"{result.tokens_in or 0} in / {result.tokens_out or 0} out tokens"
            )
            components.html(result.doc.full_html, height=600, scrolling=True)
            html_export = build_lesson_html(lesson.name, result.doc.full_html)
        else:
            st.info("Select Generate Content to create the lesson material.")
        edit_col, download_col, _ = st.columns([1, 1, 3])
        edit_col.button("Edit", disabled=True, key="edit_html_button")
        download_col.download_button(
            "Download HTML",
            data=html_export,
            file_name=safe_filename(lesson.name, ".html"),
            mime="text/html",
            disabled=not html_export,
            key="download_html_button",
        )

    with quiz_tab:
        generated = st.session_state.get("generated_quiz")
        quiz_export = b""
        if generated and generated["lesson_id"] == lesson.id:
            result = generated["result"]
            st.caption(
                f"{result.model} · {result.prompt_version} · "
                f"{result.tokens_in or 0} in / {result.tokens_out or 0} out tokens"
            )
            render_quiz(result.doc)
            quiz_export = build_quiz_workbook(lesson.name, result.doc)
        else:
            st.info("Select Generate Content to create the MCQ quiz.")
        edit_col, download_col, _ = st.columns([1, 1, 3])
        edit_col.button("Edit", disabled=True, key="edit_quiz_button")
        download_col.download_button(
            "Download Excel",
            data=quiz_export,
            file_name=safe_filename(lesson.name, ".xlsx"),
            mime=(
                "application/vnd.openxmlformats-officedocument"
                ".spreadsheetml.sheet"
            ),
            disabled=not quiz_export,
            key="download_quiz_button",
        )


def render_curriculum(
    service: ExplorerService,
    provider: AIProvider | None,
    resolver: SourceResolver | None = None,
    store: GenerationStore | None = None,
) -> None:
    if resolver is None:
        resolver = SourceResolver(
            html_base=load_settings().html_cdn_base_url
        )
    if store is None:
        store = GenerationStore(load_settings().sqlite_path)
    courses = service.list_courses()
    unassigned = service.list_unassigned_cohorts()
    if not courses and not unassigned:
        st.info("No courses or cohorts available.")
        return

    if st.session_state.pop(CLEAR_FIND_KEY, False):
        st.session_state[FIND_COHORT_KEY] = None
        st.session_state[LAST_FIND_KEY] = None

    course_options = list(courses)
    if unassigned:
        course_options.append(UNASSIGNED_COURSE)
    course_labels = _course_labels(course_options)

    cohort_pairs = [
        (course, cohort)
        for course in courses
        for cohort in service.list_cohorts(course.id)
    ] + [
        (UNASSIGNED_COURSE, cohort) for cohort in unassigned
    ]
    find_labels = _find_labels(cohort_pairs)
    finder = st.selectbox(
        "Find a cohort (any course)",
        [None] + cohort_pairs,
        format_func=lambda item: (
            "— choose a cohort —"
            if item is None
            else find_labels[item]
        ),
        key=FIND_COHORT_KEY,
    )
    if finder is not None and st.session_state.get(LAST_FIND_KEY) != finder:
        found_course, found_cohort = finder
        st.session_state[COURSE_KEY] = found_course
        st.session_state[_cohort_key(found_course.id)] = found_cohort
        st.session_state[ACTIVE_COURSE_KEY] = found_course.id
        st.session_state[ACTIVE_COHORT_KEY] = (
            found_course.id,
            found_cohort.id,
        )
        st.session_state[EXPANDED_KEY] = set()
        st.session_state[SELECTED_KEY] = None
        st.session_state[LAST_FIND_KEY] = finder
    elif finder is None:
        st.session_state.pop(LAST_FIND_KEY, None)

    course = st.selectbox(
        "Course / Curriculum",
        course_options,
        format_func=lambda item: course_labels[item.id],
        key=COURSE_KEY,
    )
    if st.session_state.get(ACTIVE_COURSE_KEY) != course.id:
        st.session_state[ACTIVE_COURSE_KEY] = course.id
        st.session_state[EXPANDED_KEY] = set()
        st.session_state[SELECTED_KEY] = None
        st.session_state.pop(_cohort_key(course.id), None)
        st.session_state[CLEAR_FIND_KEY] = True
        st.rerun()

    cohorts = (
        unassigned
        if course.id == UNASSIGNED_COURSE_ID
        else service.list_cohorts(course.id)
    )
    if not cohorts:
        st.info("No cohorts are linked to this curriculum.")
        return

    cohort = st.selectbox(
        "Cohort",
        [None] + cohorts,
        format_func=lambda item: (
            COHORT_PLACEHOLDER if item is None else item.name
        ),
        key=_cohort_key(course.id),
    )
    if cohort is None:
        st.session_state.pop(ACTIVE_COHORT_KEY, None)
        st.session_state[EXPANDED_KEY] = set()
        st.session_state[SELECTED_KEY] = None
        if st.session_state.get(FIND_COHORT_KEY) is not None:
            st.session_state[CLEAR_FIND_KEY] = True
            st.rerun()
    elif st.session_state.get(ACTIVE_COHORT_KEY) != (course.id, cohort.id):
        st.session_state[ACTIVE_COHORT_KEY] = (course.id, cohort.id)
        st.session_state[EXPANDED_KEY] = set()
        st.session_state[SELECTED_KEY] = None
        if st.session_state.get(LAST_FIND_KEY) is not None:
            st.session_state[CLEAR_FIND_KEY] = True
            st.rerun()

    if cohort is not None:
        details = " · ".join(
            part for part in (cohort.course_type, cohort.start_date) if part
        )
        if details:
            st.caption(details)

    left, right = st.columns([1, 1.3], gap="large")
    with left, st.container(border=True):
        st.subheader("Curriculum Explorer")
        if course.id == UNASSIGNED_COURSE_ID:
            st.info(
                "These cohorts have no reachable curriculum: no journey → "
                "course_content link leads to a course with linked tracks."
            )
        elif cohort is None:
            st.info("Select a cohort to view its curriculum.")
        else:
            render_tree(service, TreeLoader(service), cohort)
    with right, st.container(border=True):
        render_generation_panel(
            service,
            provider,
            st.session_state.get(SELECTED_KEY),
            resolver,
            store,
        )
