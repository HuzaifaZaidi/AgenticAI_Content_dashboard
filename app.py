import sys
from pathlib import Path

# Streamlit Community Cloud runs app.py from the repository root without an
# editable install. Make the src layout importable there; locally this is a
# no-op because the package is already installed.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import streamlit as st

from dashboard.ai.deepseek import DeepSeekProvider
from dashboard.config import load_settings
from dashboard.repositories.factory import RepositoryChoice, build_repository
from dashboard.services.explorer import ExplorerService
from dashboard.storage.db import GenerationStore
from dashboard.ui.curriculum import render_curriculum
from dashboard.ui.history import render_history
from dashboard.ui.settings import (
    USER_API_KEY,
    USER_MODEL,
    render_settings,
)

DATA_PATH = Path(__file__).parent / "data" / "sample_curriculum.json"

NAV_ITEMS = ["Curriculum", "Generation History", "Settings"]


@st.cache_resource
def get_repository() -> RepositoryChoice:
    return build_repository(load_settings(), DATA_PATH)


@st.cache_resource
def get_store() -> GenerationStore:
    return GenerationStore(load_settings().sqlite_path)


def get_provider() -> DeepSeekProvider | None:
    """Build a provider for the current session only.

    Deliberately not cached: ``st.cache_resource`` is shared across browser
    sessions, and one user's API key must never be reused by another.
    """
    api_key = st.session_state.get(USER_API_KEY)
    if not api_key:
        return None
    settings = load_settings()
    return DeepSeekProvider(
        api_key=api_key,
        base_url=settings.deepseek_base_url,
        model=st.session_state.get(USER_MODEL) or settings.deepseek_model,
        timeout_seconds=settings.ai_timeout_seconds,
    )


st.set_page_config(page_title="Alma Content Studio", layout="wide")

choice = get_repository()
service = ExplorerService(choice.repository)
counts = service.counts()

with st.sidebar:
    st.markdown("## Alma Content Studio")
    nav = st.radio("Navigation", NAV_ITEMS, key="nav", label_visibility="collapsed")
    st.caption(
        "Data: LIVE Metabase" if choice.source == "live" else "Data: SAMPLE (synthetic)"
    )
    if st.button("Reload data", key="reload_data"):
        get_repository.clear()
        st.rerun()

st.title("Alma Content Studio")
st.caption(
    "Explore the curriculum and generate HTML lesson material and MCQ quizzes "
    "for any lesson, on demand."
)
if choice.error:
    st.warning(
        "Live Metabase is unavailable, so the app is showing synthetic sample "
        f"data. {choice.error}"
    )
st.caption(
    f"Data source: {'Live Metabase' if choice.source == 'live' else 'Synthetic sample'}"
    f" · {counts.cohorts} cohorts · {counts.courses} courses · "
    f"{counts.tracks} tracks · {counts.modules} modules · "
    f"{counts.chapters} chapters · {counts.lessons} lessons"
)

if nav == "Curriculum":
    render_curriculum(service, get_provider(), store=get_store())
elif nav == "Generation History":
    render_history(get_store())
else:
    render_settings()
