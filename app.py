from pathlib import Path

import streamlit as st

from dashboard.ai.deepseek import DeepSeekProvider
from dashboard.config import load_settings
from dashboard.repositories.sample import SampleCurriculumRepository
from dashboard.services.explorer import ExplorerService
from dashboard.ui.curriculum import render_curriculum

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
    render_curriculum(service, get_provider())
elif nav == "Generation History":
    st.info("Generation history arrives with the SQLite store in P9.")
else:
    st.info("Model and export settings will be configured here later.")
