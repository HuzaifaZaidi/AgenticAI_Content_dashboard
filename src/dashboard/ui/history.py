"""Generation history page."""

from __future__ import annotations

import streamlit as st

from dashboard.storage.db import GenerationStore


def render_history(store: GenerationStore) -> None:
    st.subheader("Generation History")

    rows = store.list_recent()
    if not rows:
        st.info("No generations yet. Generate a lesson or quiz to start the history.")
        return

    table = [
        {
            "Lesson": row["lesson_name"],
            "Kind": row["kind"],
            "Prompt": row["prompt_version"],
            "Model": row["model"],
            "Tokens": f"{row['tokens_in'] or 0} / {row['tokens_out'] or 0}",
            "Source": row["source_kind"] or "",
            "Created (UTC)": row["created_at"],
            "Approved": "yes" if row["approved_at"] else "no",
        }
        for row in rows
    ]
    st.dataframe(table, hide_index=True, use_container_width=True)
