"""Cohort-first curriculum page.

The tree is built from buttons. Expansion and selection live in session state.
Only open branches are fetched, through TreeLoader.
"""

from __future__ import annotations

import streamlit as st
import streamlit.components.v1 as components

from dashboard.ai.provider import AIProvider
from dashboard.config import load_settings
from dashboard.models import (
    Chapter,
    Cohort,
    Course,
    LessonActivity,
    LessonPath,
    LessonSummary,
    Module,
    Track,
)
from dashboard.services.explorer import ExplorerService
from dashboard.services.lesson_generator import GenerationError, generate_lesson
from dashboard.services.sources import SourceResolver
from dashboard.services.tree import TreeLoader

COHORT_KEY = "filter_cohort"
EXPANDED_KEY = "expanded_nodes"
SELECTED_KEY = "selected_lesson_path"
ACTIVE_COHORT_KEY = "active_cohort_id"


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


def _track_label(track: Track) -> str:
    parts = [track.name]
    if track.track_type:
        parts.append(track.track_type)
    parts.append(f"#{track.id}")
    return " · ".join(parts)


def render_activities(activities: list[LessonActivity]) -> None:
    if not activities:
        return
    st.markdown("**Lesson activities**")
    rows = [
        {
            "Activity": activity.title or activity.kind,
            "Details": activity.detail,
            "Link": activity.url or None,
        }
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
        f"tree_lesson_{lesson.id}",
        lesson.name,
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
    st.caption("Tracks grouped by the course's programme (derived).")

    expanded = st.session_state.get(EXPANDED_KEY, set())
    tracks = loader.tracks(course.id)

    for track in tracks:
        if not _toggle_row(
            1, f"track:{track.id}", f"tree_track_{track.id}", _track_label(track)
        ):
            continue

        modules = loader.modules(track.id, expanded)
        for module in modules:
            if not _toggle_row(
                2, f"module:{module.id}", f"tree_module_{module.id}", module.name
            ):
                continue

            chapters = loader.chapters(module.id, expanded)
            for chapter in chapters:
                if not _toggle_row(
                    3,
                    f"chapter:{chapter.id}",
                    f"tree_chapter_{chapter.id}",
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


def render_generation_panel(
    service: ExplorerService,
    provider: AIProvider | None,
    path: LessonPath | None,
    resolver: SourceResolver,
) -> None:
    st.subheader("Generate Content for Lesson")

    if path is None:
        st.info("Select a lesson from the tree.")
        return

    lesson = path.lesson
    source = service.get_lesson(lesson.id)
    activities = service.list_lesson_activities(lesson.id)
    resolved = resolver.resolve(source, activities)
    has_source = resolved is not None and bool(resolved.text.strip())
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

    if resolved is not None and resolved.kind:
        st.caption(f"Source: {resolved.kind}")
    render_activities(activities)

    st.markdown("**What do you want to generate?**")
    left, right = st.columns(2)
    generate_html = left.checkbox(
        "HTML Lesson (Learning Material)", value=True, key="option_html"
    )
    right.checkbox("MCQ Quiz", value=True, key="option_quiz")

    questions_col, difficulty_col, button_col = st.columns([1, 1, 1.2])
    questions_col.selectbox(
        "Number of Questions", [5, 8, 10], index=1, key="option_questions"
    )
    difficulty_col.selectbox(
        "Difficulty Level",
        ["Beginner", "Intermediate", "Advanced", "Mixed"],
        index=3,
        key="option_difficulty",
    )
    button_col.write("")
    can_generate = provider is not None and has_source
    clicked = button_col.button(
        "Generate Content",
        type="primary",
        disabled=not can_generate,
        key="generate_button",
    )
    if resolved is not None and not resolved.published:
        st.caption(
            "This Notion page is not published; generation is unavailable."
        )
    elif not has_source:
        kinds = ", ".join(source.materials) or "no materials"
        st.caption(
            f"This lesson has no usable source ({kinds}); "
            "generation is unavailable."
        )
    elif provider is None:
        st.caption("Set DEEPSEEK_API_KEY in .env to enable generation.")

    if clicked:
        if not generate_html:
            st.info("Quiz generation arrives in P7.")
        else:
            with st.spinner("Generating lesson..."):
                try:
                    result = generate_lesson(
                        provider,
                        source,
                        track_name=path.track.name,
                        module_name=path.module.name,
                        chapter_name=path.chapter.name,
                    )
                except GenerationError as exc:
                    st.error(str(exc))
                else:
                    st.session_state["generated_lesson"] = {
                        "lesson_id": lesson.id,
                        "result": result,
                    }

    original_tab, html_tab, quiz_tab = st.tabs(
        ["Lesson (Original)", "Generated HTML", "Generated Quiz"]
    )

    with original_tab:
        if has_source:
            st.markdown(resolved.text)
            with st.expander("View source text"):
                st.code(resolved.text, language="markdown")
            if resolved.url:
                st.caption(f"Source: {resolved.kind} · {resolved.url}")
        else:
            st.info("This lesson has no usable source.")

    with html_tab:
        generated = st.session_state.get("generated_lesson")
        if generated and generated["lesson_id"] == lesson.id:
            result = generated["result"]
            st.caption(
                f"{result.model} · {result.prompt_version} · "
                f"{result.tokens_in or 0} in / {result.tokens_out or 0} out tokens"
            )
            components.html(result.doc.full_html, height=600, scrolling=True)
        else:
            st.info("Select Generate Content to create the lesson material.")
        edit_col, download_col, _ = st.columns([1, 1, 3])
        edit_col.button("Edit", disabled=True, key="edit_html_button")
        download_col.button("Download", disabled=True, key="download_html_button")

    with quiz_tab:
        st.info("Select Generate Content to create the MCQ quiz.")
        edit_col, download_col, _ = st.columns([1, 1, 3])
        edit_col.button("Edit", disabled=True, key="edit_quiz_button")
        download_col.button("Download", disabled=True, key="download_quiz_button")


def render_curriculum(
    service: ExplorerService,
    provider: AIProvider | None,
    resolver: SourceResolver | None = None,
) -> None:
    if resolver is None:
        resolver = SourceResolver(
            html_base=load_settings().html_cdn_base_url
        )
    cohorts = service.list_cohorts()
    if not cohorts:
        st.info("No cohorts available.")
        return

    cohort = st.selectbox(
        "Cohort",
        cohorts,
        format_func=lambda item: item.name,
        key=COHORT_KEY,
    )
    if st.session_state.get(ACTIVE_COHORT_KEY) != cohort.id:
        st.session_state[ACTIVE_COHORT_KEY] = cohort.id
        st.session_state[EXPANDED_KEY] = set()
        st.session_state[SELECTED_KEY] = None

    details = " · ".join(
        part for part in (cohort.course_type, cohort.start_date) if part
    )
    if details:
        st.caption(details)

    left, right = st.columns([1, 1.3], gap="large")
    with left, st.container(border=True):
        st.subheader("Curriculum Explorer")
        render_tree(service, TreeLoader(service), cohort)
    with right, st.container(border=True):
        render_generation_panel(
            service,
            provider,
            st.session_state.get(SELECTED_KEY),
            resolver,
        )
