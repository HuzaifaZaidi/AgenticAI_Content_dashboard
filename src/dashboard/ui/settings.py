"""Settings page: change the DeepSeek model and API key.

The key is written to the local, gitignored .env file. It is never rendered,
logged, or committed. Only the model and key are editable; the data source and
history path remain environment configuration.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import streamlit as st

from dashboard.config import load_settings
from dashboard.services.settings_store import save_deepseek_settings

SAVED_KEY = "settings_saved"


def render_settings(
    *,
    on_saved: Callable[[], None] | None = None,
    dotenv_path: str | Path | None = None,
) -> None:
    st.subheader("Settings")

    if st.session_state.pop(SAVED_KEY, False):
        st.success("Settings saved. New generations will use them.")

    settings = load_settings()
    st.caption(
        "The API key is stored in the local, gitignored .env file. "
        "It is never displayed or committed."
    )

    key_col, model_col = st.columns(2)
    with key_col, st.container(border=True):
        st.markdown("**DeepSeek API key**")
        st.caption(
            "Status: Configured"
            if settings.has_api_key
            else "Status: Not configured"
        )
        st.caption("Leave the new-key field blank to keep the current key.")
    with model_col, st.container(border=True):
        st.markdown("**DeepSeek model**")
        st.caption(f"Current model: {settings.deepseek_model}")
        st.caption(f"Base URL: {settings.deepseek_base_url}")

    if settings.app_env == "production":
        st.info(
            "Editing is disabled in production. Set DEEPSEEK_API_KEY and "
            "DEEPSEEK_MODEL in the Streamlit Cloud secrets, then reboot the "
            "app."
        )
        return

    with st.form("deepseek_settings"):
        model = st.text_input(
            "DeepSeek model",
            value=settings.deepseek_model,
            key="settings_model",
        )
        api_key = st.text_input(
            "New API key",
            value="",
            type="password",
            key="settings_api_key",
            placeholder="Leave blank to keep the current key",
        )
        clear_key = st.checkbox(
            "Remove the stored API key",
            value=False,
            key="settings_clear_key",
            help="Generation will be disabled until a new key is saved.",
        )
        submitted = st.form_submit_button(
            "Save settings",
            type="primary",
            key="settings_save",
        )

    if submitted:
        if clear_key and api_key.strip():
            st.error("Choose either a new key or removal, not both.")
            return
        try:
            save_deepseek_settings(
                model=model,
                api_key=api_key,
                clear_api_key=clear_key,
                dotenv_path=dotenv_path,
            )
        except ValueError as exc:
            st.error(str(exc))
        else:
            if on_saved is not None:
                on_saved()
            st.session_state[SAVED_KEY] = True
            st.rerun()
