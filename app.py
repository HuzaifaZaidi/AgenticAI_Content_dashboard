from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from dashboard.ai.deepseek import DeepSeekProvider
from dashboard.config import load_settings
from dashboard.repositories.sample import SampleCurriculumRepository
from dashboard.services.explorer import ExplorerService
from dashboard.services.lesson_generator import GenerationError, generate_lesson

DATA_PATH = Path(__file__).parent / "data" / "sample_curriculum.json"

NAV_ITEMS = ["Curriculum", "Generation History", "Settings"]


@st.cache_resource
def get_repository() -> SampleCurriculumRepository:
    return SampleCurriculumRepository.from_file(DATA_PATH)


@st.cache_resource
def get_provider() -> DeepSeekProvider | None:
    settings = load_settings()
    if not settings.has_api_key:
        return None
    return DeepSeekProvider(
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,
        model=settings.deepseek_model,
        timeout_seconds=settings.ai_timeout_seconds,
    )


def level_select(label: str, items: list, key: str, empty_message: str):
    """Selectbox that degrades gracefully when a level has no options."""
    if not items:
        st.selectbox(label, [empty_message], disabled=True, key=key)
        return None
    return st.selectbox(label, items, format_func=lambda item: item.name, key=key)


def render_filters(service: ExplorerService):
    tracks = service.list_tracks()
    columns = st.columns(3)

    with columns[0]:
        track = level_select("Track", tracks, "filter_track", "No tracks")
    modules = service.list_modules(track.id) if track else []
    with columns[1]:
        module = level_select(
            "Module", modules, f"filter_module_{track.id}" if track else "filter_module", "No modules"
        )
    chapters = service.list_chapters(module.id) if module else []
    with columns[2]:
        chapter = level_select(
            "Chapter",
            chapters,
            f"filter_chapter_{module.id}" if module else "filter_chapter",
            "No chapters",
        )
    return track, module, chapter


def render_journeys(service: ExplorerService, track) -> None:
    journeys = service.journeys_for_track(track.id)
    if journeys:
        names = " · ".join(journey.name for journey in journeys)
        st.caption(f"Journeys: {names}  (derived from lesson links)")
    else:
        st.caption("Journeys: none include lessons from this track (derived).")


def render_generation_panel(
    service: ExplorerService, provider, track, module, chapter, lesson
) -> None:
    st.subheader("Generate Content for Lesson")

    if lesson is None:
        st.info("Select a chapter that has lessons.")
        return

    with st.container(border=True):
        st.markdown(f"**{lesson.name}**")
        st.caption(service.breadcrumb(track=track, module=module, chapter=chapter))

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
    can_generate = provider is not None and lesson is not None
    clicked = button_col.button(
        "Generate Content",
        type="primary",
        disabled=not can_generate,
        key="generate_button",
    )
    if not can_generate:
        st.caption("Set DEEPSEEK_API_KEY in .env to enable generation.")

    if clicked:
        if not generate_html:
            st.info("Quiz generation arrives in P7.")
        else:
            with st.spinner("Generating lesson..."):
                try:
                    result = generate_lesson(
                        provider,
                        service.get_lesson(lesson.id),
                        track_name=track.name,
                        module_name=module.name if module else "",
                        chapter_name=chapter.name if chapter else "",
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

    content = service.get_lesson(lesson.id).content
    with original_tab:
        st.markdown(content)
        with st.expander("View Markdown source"):
            st.code(content, language="markdown")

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


def render_curriculum(service: ExplorerService) -> None:
    track, module, chapter = render_filters(service)
    if track is None:
        st.info("No curriculum data available.")
        return

    render_journeys(service, track)
    st.divider()

    lessons = service.list_lessons(chapter.id) if chapter else []
    left, right = st.columns([1, 2], gap="large")

    with left, st.container(border=True):
        st.subheader(f"Lessons ({len(lessons)})")
        if lessons and chapter is not None:
            lesson = st.radio(
                "Lesson",
                lessons,
                format_func=lambda item: item.name,
                label_visibility="collapsed",
                key=f"lesson_choice_{chapter.id}",
            )
        else:
            lesson = None
            st.info("Choose a chapter to see its lessons.")

    with right, st.container(border=True):
        render_generation_panel(service, get_provider(), track, module, chapter, lesson)


st.set_page_config(page_title="Program Internal Dashboard", layout="wide")

service = ExplorerService(get_repository())
counts = service.counts()

with st.sidebar:
    st.markdown("## Program Dashboard")
    nav = st.radio("Navigation", NAV_ITEMS, key="nav", label_visibility="collapsed")

st.title("Program Internal Dashboard")
st.caption(
    "Explore the curriculum and generate HTML lesson material and MCQ quizzes "
    "for any lesson, on demand."
)
st.caption(
    f"Sample data: {counts.cohorts} cohorts · {counts.courses} courses · "
    f"{counts.tracks} tracks · {counts.modules} modules · "
    f"{counts.chapters} chapters · {counts.lessons} lessons"
)

if nav == "Curriculum":
    render_curriculum(service)
elif nav == "Generation History":
    st.info("Generation history arrives with the SQLite store in P9.")
else:
    st.info("Model and export settings will be configured here later.")
