from pathlib import Path

import streamlit as st

from dashboard.repositories.sample import SampleCurriculumRepository
from dashboard.services.explorer import ExplorerService

DATA_PATH = Path(__file__).parent / "data" / "sample_curriculum.json"

NAV_ITEMS = [
    "Generate Content",
    "Curriculum Explorer",
    "Saved Outputs",
    "History & Logs",
    "Settings",
]

PLACEHOLDERS = {
    "Saved Outputs": "Saved generations arrive with the SQLite store in P9.",
    "History & Logs": "Generation history arrives with the SQLite store in P9.",
    "Settings": "Model and export settings will be configured here later.",
}


@st.cache_resource
def get_repository() -> SampleCurriculumRepository:
    return SampleCurriculumRepository.from_file(DATA_PATH)


def select_curriculum(service: ExplorerService, page_key: str):
    """Cascade selectors: each level loads only when the parent is chosen."""
    query = st.text_input(
        "Search tracks",
        key=f"search_{page_key}",
        placeholder="Search track...",
    )
    tracks = service.list_tracks()
    if query:
        needle = query.strip().lower()
        tracks = [track for track in tracks if needle in track.name.lower()]

    if not tracks:
        st.warning("No tracks match that search.")
        return None, None, None, None

    track = st.selectbox(
        "Track", tracks, format_func=lambda item: item.name, key=f"track_{page_key}"
    )

    module = chapter = lesson = None
    modules = service.list_modules(track.id)
    if modules:
        module = st.selectbox(
            "Module",
            modules,
            format_func=lambda item: item.name,
            key=f"module_{page_key}_{track.id}",
        )
    else:
        st.caption("No modules in this track.")

    if module is not None:
        chapters = service.list_chapters(module.id)
        if chapters:
            chapter = st.selectbox(
                "Chapter",
                chapters,
                format_func=lambda item: item.name,
                key=f"chapter_{page_key}_{module.id}",
            )
        else:
            st.caption("No chapters in this module.")

    if chapter is not None:
        lessons = service.list_lessons(chapter.id)
        if lessons:
            lesson = st.selectbox(
                "Lesson",
                lessons,
                format_func=lambda item: item.name,
                key=f"lesson_{page_key}_{chapter.id}",
            )
        else:
            st.caption("No lessons in this chapter.")

    return track, module, chapter, lesson


def render_journeys(service: ExplorerService, track) -> None:
    journeys = service.journeys_for_track(track.id)
    st.markdown("**Journeys containing this track**")
    st.caption("Derived from lesson links, not an explicit assignment.")
    if journeys:
        st.write(", ".join(journey.name for journey in journeys))
    else:
        st.caption("No journeys include lessons from this track.")


def render_metrics(service: ExplorerService) -> None:
    counts = service.counts()
    values = [
        ("Tracks", counts.tracks),
        ("Modules", counts.modules),
        ("Chapters", counts.chapters),
        ("Lessons", counts.lessons),
    ]
    for column, (label, value) in zip(st.columns(4), values):
        column.metric(label, value)


def render_generate(service: ExplorerService) -> None:
    left, middle, right = st.columns([1.1, 1, 1.5], gap="large")

    with left, st.container(border=True):
        st.subheader("Curriculum")
        track, module, chapter, lesson = select_curriculum(service, "generate")
        if track is not None:
            render_journeys(service, track)

    with middle, st.container(border=True):
        st.subheader("Generate with AI")
        st.selectbox("Content level", ["Lesson"], disabled=True, key="level_generate")

        st.markdown("**Selected content**")
        if lesson is not None:
            with st.container(border=True):
                st.write(f"**{lesson.name}**")
                st.caption(service.breadcrumb(track, module, chapter))
        else:
            st.caption("Select a lesson in the Curriculum pane.")

        st.markdown("**Generate**")
        st.checkbox(
            "HTML Learning Material", value=True, disabled=True, key="option_html"
        )
        st.checkbox("MCQ Quiz", value=True, disabled=True, key="option_quiz")

        with st.expander("Generation options", expanded=True):
            st.selectbox(
                "No. of questions", [5, 8, 10], index=1, disabled=True, key="option_count"
            )
            st.selectbox(
                "Difficulty level",
                ["Easy", "Medium", "Hard", "Mixed"],
                index=3,
                disabled=True,
                key="option_difficulty",
            )
            st.text_input(
                "Tone / Style", "AlmaBetter (default)", disabled=True, key="option_tone"
            )

        st.button("Generate Content", disabled=True, key="generate_button")
        st.caption("Layout preview only. Generation is wired in P6.")

    with right, st.container(border=True):
        st.subheader("Generated Output")
        edit_col, download_col = st.columns(2)
        edit_col.button("Edit", disabled=True, key="edit_button")
        download_col.button("Download", disabled=True, key="download_button")

        html_tab, quiz_tab = st.tabs(["HTML (Learning Material)", "Quiz (MCQs)"])
        with html_tab:
            st.info("No generated HTML yet.")
        with quiz_tab:
            st.info("No generated quiz yet.")


def render_explorer(service: ExplorerService) -> None:
    left, right = st.columns([1, 2.2], gap="large")

    with left, st.container(border=True):
        st.subheader("Curriculum")
        track, module, chapter, lesson = select_curriculum(service, "explorer")
        if track is not None:
            render_journeys(service, track)

    with right:
        if lesson is None:
            st.info("Select a lesson in the Curriculum pane.")
            return

        st.header(lesson.name)
        st.caption(service.breadcrumb(track, module, chapter))
        content = service.get_lesson(lesson.id).content

        rendered_tab, source_tab = st.tabs(["Rendered", "Source"])
        with rendered_tab:
            st.markdown(content)
        with source_tab:
            st.code(content, language="markdown")


st.set_page_config(page_title="Program Internal Dashboard", layout="wide")

service = ExplorerService(get_repository())

with st.sidebar:
    st.markdown("## Program Dashboard")
    nav = st.radio("Navigation", NAV_ITEMS, key="nav", label_visibility="collapsed")

st.title("Program Internal Dashboard")
st.caption(
    "Explore curriculum content and generate HTML lessons and MCQ quizzes with AI."
)
st.caption("Development data: synthetic sample curriculum, not production.")

render_metrics(service)
st.divider()

if nav == "Generate Content":
    render_generate(service)
elif nav == "Curriculum Explorer":
    render_explorer(service)
else:
    st.info(PLACEHOLDERS.get(nav, "Not built yet."))
