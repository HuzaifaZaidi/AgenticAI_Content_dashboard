"""Quiz generation workflow.

One provider call, schema validation, an exact question-count check, and
exactly one retry. This is a workflow: the code decides every step.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from string import Template

from pydantic import ValidationError

from dashboard.ai.provider import AIProvider, AIProviderError
from dashboard.ai.schemas import QuizDoc
from dashboard.models import Lesson

PROMPT_VERSION = "quiz_v1"
PROMPT_PATH = Path(__file__).resolve().parents[3] / "prompts" / "quiz_v1.md"
MAX_CONTENT_CHARS = 20_000  # provisional until the longest real lesson is measured


class QuizGenerationError(Exception):
    """Quiz generation failed after one retry."""


@dataclass(frozen=True)
class GeneratedQuiz:
    doc: QuizDoc
    prompt_version: str
    model: str
    tokens_in: int | None
    tokens_out: int | None


def load_prompt() -> tuple[str, Template]:
    text = PROMPT_PATH.read_text(encoding="utf-8")
    system_part, user_part = text.split("## System", 1)[1].split("## User", 1)
    return system_part.strip(), Template(user_part.strip())


def generate_quiz(
    provider: AIProvider,
    lesson: Lesson,
    *,
    track_name: str,
    module_name: str,
    chapter_name: str,
    source_text: str | None = None,
    question_count: int = 8,
    difficulty: str = "mixed",
) -> GeneratedQuiz:
    system, template = load_prompt()
    raw_content = source_text if source_text is not None else lesson.content
    content = raw_content[:MAX_CONTENT_CHARS]
    user = template.safe_substitute(
        track=track_name,
        module=module_name,
        chapter=chapter_name,
        lesson=lesson.name,
        content=content,
        count=question_count,
        difficulty=difficulty,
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
            doc = QuizDoc.model_validate(result.data)
            if len(doc.questions) != question_count:
                raise ValueError(
                    f"expected {question_count} questions, got {len(doc.questions)}"
                )
            return GeneratedQuiz(
                doc=doc,
                prompt_version=PROMPT_VERSION,
                model=result.model,
                tokens_in=result.tokens_in,
                tokens_out=result.tokens_out,
            )
        except (ValidationError, ValueError, AIProviderError) as exc:
            last_error = exc

    raise QuizGenerationError(
        f"Quiz generation failed after {attempt} attempts: {last_error}"
    ) from last_error
