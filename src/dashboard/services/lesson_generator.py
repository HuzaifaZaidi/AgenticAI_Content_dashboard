"""Lesson generation workflow.

One provider call, schema validation, sanitization, and exactly one retry.
This is a workflow: the code decides every step.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from string import Template

from pydantic import ValidationError

from dashboard.ai.provider import AIProvider, AIProviderError
from dashboard.ai.schemas import LessonDoc, LessonSection
from dashboard.models import Lesson
from dashboard.services.html_sanitizer import sanitize_html

PROMPT_VERSION = "lesson_v1"
PROMPT_PATH = Path(__file__).resolve().parents[3] / "prompts" / "lesson_v1.md"
MAX_CONTENT_CHARS = 20_000  # provisional until the longest real lesson is measured


class GenerationError(Exception):
    """Generation failed after one retry."""


@dataclass(frozen=True)
class GeneratedLesson:
    doc: LessonDoc
    prompt_version: str
    model: str
    tokens_in: int | None
    tokens_out: int | None


def load_prompt() -> tuple[str, Template]:
    text = PROMPT_PATH.read_text(encoding="utf-8")
    system_part, user_part = text.split("## System", 1)[1].split("## User", 1)
    return system_part.strip(), Template(user_part.strip())


def _sanitize(doc: LessonDoc) -> LessonDoc:
    sections = [
        LessonSection(
            heading=sanitize_html(section.heading),
            body_html=sanitize_html(section.body_html),
        )
        for section in doc.sections
    ]
    return doc.model_copy(
        update={"sections": sections, "full_html": sanitize_html(doc.full_html)}
    )


def generate_lesson(
    provider: AIProvider,
    lesson: Lesson,
    *,
    track_name: str,
    module_name: str,
    chapter_name: str,
    source_text: str | None = None,
) -> GeneratedLesson:
    system, template = load_prompt()
    raw_content = source_text if source_text is not None else lesson.content
    content = raw_content[:MAX_CONTENT_CHARS]
    user = template.safe_substitute(
        track=track_name,
        module=module_name,
        chapter=chapter_name,
        lesson=lesson.name,
        content=content,
    )

    last_error: Exception | None = None
    for attempt in range(1, 3):
        prompt = user
        if last_error is not None:
            prompt += (
                "\n\nYour previous answer failed validation: "
                f"{last_error}. Return corrected JSON only."
            )
        try:
            result = provider.complete_json(system=system, user=prompt)
            doc = _sanitize(LessonDoc.model_validate(result.data))
            return GeneratedLesson(
                doc=doc,
                prompt_version=PROMPT_VERSION,
                model=result.model,
                tokens_in=result.tokens_in,
                tokens_out=result.tokens_out,
            )
        except (ValidationError, AIProviderError) as exc:
            last_error = exc

    raise GenerationError(
        f"Lesson generation failed after {attempt} attempts: {last_error}"
    ) from last_error
