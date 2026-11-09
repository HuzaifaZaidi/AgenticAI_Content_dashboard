"""Settings page: per-session DeepSeek model and API key.

The key lives only in Streamlit session state. It is not written to disk, not
committed, not shared with other users, and never displayed. Each visitor
supplies their own key.
"""

from __future__ import annotations

import re

import streamlit as st

from dashboard.config import load_settings

USER_API_KEY = "user_deepseek_api_key"
USER_MODEL = "user_deepseek_model"
SAVED_KEY = "settings_saved"
CLEAR_INPUTS_KEY = "settings_clear_inputs"

_MODEL_PATTERN = re.compile(r"[A-Za-z0-9._:/@-]+")


def render_settings() -> None:
    st.subheader("Settings")

    # Clear the secret input before the widget is instantiated on the next run.
    if st.session_state.pop(CLEAR_INPUTS_KEY, False):
        st.session_state.pop("settings_api_key", None)
        st.session_state.pop("settings_clear_key", None)

    if st.session_state.pop(SAVED_KEY, False):
        st.success("Settings saved for this session.")

    settings = load_settings()
    session_key = st.session_state.get(USER_API_KEY)
    model = st.session_state.get(USER_MODEL) or settings.deepseek_model

    st.caption(
        "Your DeepSeek API key is used only in this browser session. It is "
        "never stored in the repository, saved to disk, or shared with other "
        "users."
    )

    key_col, model_col = st.columns(2)
    with key_col, st.container(border=True):
        st.markdown("**DeepSeek API key**")
        st.caption(
            "Status: Configured for this session"
            if session_key
            else "Status: Not configured"
        )
        if not session_key:
            st.warning("Set your DeepSeek API key below before generating.")
    with model_col, st.container(border=True):
        st.markdown("**DeepSeek model**")
        st.caption(f"Current model: {model}")
        st.caption(f"Base URL: {settings.deepseek_base_url}")

    with st.form("deepseek_settings"):
        model_input = st.text_input(
            "DeepSeek model",
            value=model,
            key="settings_model",
        )
        api_key = st.text_input(
            "DeepSeek API key",
            value="",
            type="password",
            key="settings_api_key",
            placeholder=(
                "Leave blank to keep the current session key"
                if session_key
                else "Enter your DeepSeek API key"
            ),
        )
        clear_key = st.checkbox(
            "Remove the key from this session",
            value=False,
            key="settings_clear_key",
        )
        submitted = st.form_submit_button(
            "Save settings",
            type="primary",
            key="settings_save",
        )

    if submitted:
        model_value = (model_input or "").strip()
        key_value = (api_key or "").strip()

        if not _MODEL_PATTERN.fullmatch(model_value):
            st.error(
                "Model must be a non-empty name without spaces or line breaks."
            )
            return
        if clear_key and key_value:
            st.error("Choose either a new key or removal, not both.")
            return
        if key_value and (
            "\n" in key_value
            or "\r" in key_value
            or any(character.isspace() for character in key_value)
        ):
            st.error("API key must not contain spaces or line breaks.")
            return

        st.session_state[USER_MODEL] = model_value
        if clear_key:
            st.session_state.pop(USER_API_KEY, None)
        elif key_value:
            st.session_state[USER_API_KEY] = key_value
        st.session_state[SAVED_KEY] = True
        st.session_state[CLEAR_INPUTS_KEY] = True
        st.rerun()
