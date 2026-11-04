import streamlit as st

from dashboard.config import load_settings

st.set_page_config(page_title="Program Internal Dashboard", layout="wide")

settings = load_settings()

st.title("Program Internal Dashboard")
st.caption("Phase 3 skeleton. The explorer and generation are not built yet.")

st.sidebar.header("Explorer")
st.sidebar.info("Tracks will appear here once the repository is implemented.")

st.write(
    {
        "model": settings.deepseek_model,
        "api_key": "configured" if settings.has_api_key else "not configured",
        "database": settings.sqlite_path,
    }
)
