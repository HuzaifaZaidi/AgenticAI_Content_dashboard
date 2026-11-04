from pathlib import Path

import streamlit as st

from dashboard.repositories.sample import SampleCurriculumRepository
from dashboard.services.explorer import ExplorerService

DATA_PATH = Path(__file__).parent / "data" / "sample_curriculum.json"


@st.cache_resource
def get_repository() -> SampleCurriculumRepository:
    return SampleCurriculumRepository.from_file(DATA_PATH)


st.set_page_config(page_title="Program Internal Dashboard", layout="wide")

service = ExplorerService(get_repository())
tracks = service.list_tracks()

st.title("Program Internal Dashboard")
st.caption("Development data: synthetic sample curriculum, not production.")

with st.sidebar:
    st.header("Explorer")
    track = st.selectbox("Track", tracks, format_func=lambda item: item.name, key="track")

    module = None
    chapter = None
    lesson = None

    modules = service.list_modules(track.id)
    if modules:
        module = st.selectbox(
            "Module",
            modules,
            format_func=lambda item: item.name,
            key=f"module_{track.id}",
        )
    else:
        st.info("No modules in this track.")

    if module is not None:
        chapters = service.list_chapters(module.id)
        if chapters:
            chapter = st.selectbox(
                "Chapter",
                chapters,
                format_func=lambda item: item.name,
                key=f"chapter_{module.id}",
            )
        else:
            st.info("No chapters in this module.")

    if chapter is not None:
        lessons = service.list_lessons(chapter.id)
        if lessons:
            lesson = st.selectbox(
                "Lesson",
                lessons,
                format_func=lambda item: item.name,
                key=f"lesson_{chapter.id}",
            )
        else:
            st.info("No lessons in this chapter.")

if track is not None:
    st.subheader(track.name)
    if module is not None:
        st.caption(service.breadcrumb(track, module, chapter))

    journeys = service.journeys_for_track(track.id)
    st.markdown("**Journeys containing this track**")
    st.caption("Derived from lesson links, not an explicit assignment.")
    if journeys:
        st.write(", ".join(journey.name for journey in journeys))
    else:
        st.caption("No journeys include lessons from this track.")

if lesson is not None:
    st.divider()
    st.header(lesson.name)
    st.markdown(service.get_lesson(lesson.id).content)
else:
    st.info("Select a lesson in the sidebar.")
