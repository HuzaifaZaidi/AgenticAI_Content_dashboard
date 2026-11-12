"""The real generation workflow used by the job runner.

Mirrors the Streamlit panel: resolve the source once, then run the requested
lesson and quiz workflows. One kind may fail while the other succeeds.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dashboard.services.lesson_generator import (
    GenerationError,
    generate_lesson,
)
from dashboard.services.quiz_generator import (
    QuizGenerationError,
    generate_quiz,
)

if TYPE_CHECKING:
    from dashboard.api.context import AppContext
    from dashboard.api.jobs import Job, KindState
    from dashboard.api.schemas import GenerationIn
    from dashboard.api.sessions import SessionState
    from dashboard.ai.provider import AIProvider
    from dashboard.services.sources import ResolvedSource


def _save_history(
    context: "AppContext",
    job: Job,
    kind: str,
    kind_state: "KindState",
    result,
    source_kind: str,
) -> str:
    try:
        context.store.save_generation(
            lesson_id=job.lesson_id,
            lesson_name=job.lesson_name,
            kind=kind,
            prompt_version=result.prompt_version,
            model=result.model,
            source_kind=source_kind,
            tokens_in=result.tokens_in,
            tokens_out=result.tokens_out,
            output_json=result.doc.model_dump_json(),
        )
    except Exception as exc:  # generated content is still usable
        return f"Generated, but could not save to history: {exc}"
    return ""


def _finish_lesson(
    context: "AppContext",
    session: "SessionState",
    job: Job,
    payload: "GenerationIn",
    provider: "AIProvider",
    lesson,
    resolved: "ResolvedSource",
) -> None:
    state = job.lesson
    state.status = "running"
    try:
        result = generate_lesson(
            provider,
            lesson,
            track_name=payload.track_name,
            module_name=payload.module_name,
            chapter_name=payload.chapter_name,
            source_text=resolved.text,
        )
    except GenerationError as exc:
        state.status = "failed"
        state.error = str(exc)
        return
    except Exception as exc:
        state.status = "failed"
        state.error = str(exc)
        return

    state.status = "succeeded"
    state.model = result.model
    state.prompt_version = result.prompt_version
    state.tokens_in = result.tokens_in
    state.tokens_out = result.tokens_out
    state.full_html = result.doc.full_html
    state.source_kind = resolved.kind
    state.history_warning = _save_history(
        context, job, "lesson", state, result, resolved.kind
    )


def _finish_quiz(
    context: "AppContext",
    session: "SessionState",
    job: Job,
    payload: "GenerationIn",
    provider: "AIProvider",
    lesson,
    resolved: "ResolvedSource",
) -> None:
    state = job.quiz
    state.status = "running"
    try:
        result = generate_quiz(
            provider,
            lesson,
            track_name=payload.track_name,
            module_name=payload.module_name,
            chapter_name=payload.chapter_name,
            source_text=resolved.text,
            question_count=payload.question_count,
            difficulty=payload.difficulty,
        )
    except QuizGenerationError as exc:
        state.status = "failed"
        state.error = str(exc)
        return
    except Exception as exc:
        state.status = "failed"
        state.error = str(exc)
        return

    state.status = "succeeded"
    state.model = result.model
    state.prompt_version = result.prompt_version
    state.tokens_in = result.tokens_in
    state.tokens_out = result.tokens_out
    state.quiz_doc = result.doc.model_dump()
    state.source_kind = resolved.kind
    state.history_warning = _save_history(
        context, job, "quiz", state, result, resolved.kind
    )


def run_generation(
    context: "AppContext",
    session: "SessionState",
    job: Job,
    payload: "GenerationIn",
) -> None:
    with session.lock:
        api_key = session.api_key
        model = session.model or context.settings.deepseek_model
        cached = session.resolved_sources.get(payload.lesson_id)

    if not api_key:
        job.error = "This session has no DeepSeek API key."
        return

    try:
        provider = context.provider_factory(api_key, model)
    except Exception as exc:
        job.error = str(exc)
        return

    service = context.service()
    if cached is not None:
        lesson, resolved = cached
    else:
        try:
            lesson = service.get_lesson(payload.lesson_id)
            activities = service.list_lesson_activities(payload.lesson_id)
            resolved = context.resolver_factory().resolve(lesson, activities)
        except Exception as exc:
            job.error = f"Could not load the lesson source: {exc}"
            return

        if (
            resolved is not None
            and resolved.text.strip()
            and resolved.published
        ):
            with session.lock:
                session.resolved_sources[payload.lesson_id] = (
                    lesson,
                    resolved,
                )

    if resolved is None:
        job.error = "This lesson has no usable source."
        return
    if not resolved.published:
        job.error = "This Notion page is not published; generation is unavailable."
        return
    if not resolved.text.strip():
        job.error = "This lesson has no usable source."
        return

    if payload.generate_html:
        job.stage = "generating_lesson"
        _finish_lesson(context, session, job, payload, provider, lesson, resolved)

    if payload.generate_quiz:
        job.stage = "generating_quiz"
        _finish_quiz(context, session, job, payload, provider, lesson, resolved)
