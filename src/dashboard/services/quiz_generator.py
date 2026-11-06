"""Quiz generation workflow.

One provider call, schema validation, an exact question-count check, and
exactly one retry. This is a workflow: the code decides every step.
"""

from __future__ import annotations

import hashlib
import random
import re
from dataclasses import dataclass
from pathlib import Path
from string import Template

from pydantic import ValidationError

from dashboard.ai.provider import AIProvider, AIProviderError
from dashboard.ai.schemas import QuizDoc
from dashboard.models import Lesson

PROMPT_VERSION = "quiz_v3"
PROMPT_PATH = Path(__file__).resolve().parents[3] / "prompts" / "quiz_v3.md"
MAX_CONTENT_CHARS = 40_000  # provisional until the longest real lesson is measured

_META_PATTERNS = (
    re.compile(
        r"according to the "
        r"(lesson|source|module|chapter|session|instructor|document|material)\b",
        re.I,
    ),
    # Curriculum nouns take discourse verbs including define/cover/explain.
    re.compile(
        r"\bthe (lesson|chapter|session|source|instructor|document|material) "
        r"(say|says|state|states|mention|mentions|describe|describes|"
        r"list|lists|name|names|define|defines|emphasi[sz]e|emphasi[sz]es|"
        r"explain|explains|cover|covers|is summari[sz]ed)\b",
        re.I,
    ),
    # "module" is also ordinary Python vocabulary: only discourse verbs that
    # cannot describe what a Python module does.
    re.compile(
        r"\bthe module (say|says|state|states|mention|mentions|describe|"
        r"describes|list|lists|name|names|is summari[sz]ed)\b",
        re.I,
    ),
    # "in this session/lesson" is always the document. "in the session" is
    # not: it can be a technical phrase such as "the session cookie".
    re.compile(
        r"\b(in|from) this (lesson|module|chapter|session|source)\b", re.I
    ),
    re.compile(
        r"(?:^|[.!?]\s+)(in|from) the (lesson|module|chapter|session|source)\b",
        re.I,
    ),
    re.compile(r"\b(learning objectives?|session flow)\b", re.I),
    re.compile(r"\b(session|lesson|module|course) agenda\b", re.I),
    re.compile(r"\b(lesson|module|session|chapter|course) summar(y|ies)\b", re.I),
    re.compile(r"\b(module|lesson|session)['’]?s (theme|objective|goal)\b", re.I),
    re.compile(r"\b(theme|objective|goal) is summari[sz]ed by\b", re.I),
    re.compile(r"\bby the end of the (module|lesson|session)\b", re.I),
    re.compile(r"\b(learners|students) should\b", re.I),
    re.compile(r"\bexplicitly (named|mentioned|listed|stated)\b", re.I),
    re.compile(r"\bas (shown|mentioned|stated|discussed) (in|above|earlier)\b", re.I),
    re.compile(r"\bwhat did we learn\b", re.I),
)


def _meta_question_reason(question: str) -> str | None:
    """Return the document-referential phrase in a question, if any."""
    for pattern in _META_PATTERNS:
        match = pattern.search(question)
        if match:
            return match.group(0)
    return None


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


def _describe(error: Exception) -> str:
    """A short, actionable message for the retry prompt."""
    if isinstance(error, ValidationError):
        return "; ".join(
            f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}"
            for item in error.errors()
        )
    return str(error)


def _shuffle_options(doc: QuizDoc, lesson_id: int) -> QuizDoc:
    """Shuffle options so the correct answer is not always first.

    Seeded per question, so the same generated quiz always renders in the
    same order and `correct_index` follows the correct option.
    """
    questions = []
    for index, item in enumerate(doc.questions):
        seed = int.from_bytes(
            hashlib.sha256(
                f"{lesson_id}:{index}:{item.question}".encode("utf-8")
            ).digest()[:8],
            "big",
        )
        order = list(range(len(item.options)))
        random.Random(seed).shuffle(order)
        questions.append(
            item.model_copy(
                update={
                    "options": [item.options[position] for position in order],
                    "correct_index": order.index(item.correct_index),
                }
            )
        )
    return doc.model_copy(update={"questions": questions})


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
    retry_reason = ""
    for attempt in range(1, 3):
        prompt = user
        if retry_reason:
            prompt += (
                "\n\nYour previous answer failed validation: "
                f"{retry_reason}. Return corrected JSON only."
            )
        try:
            result = provider.complete_json(system=system, user=prompt)
            doc = QuizDoc.model_validate(result.data)
            if len(doc.questions) != question_count:
                raise ValueError(
                    f"expected {question_count} questions, got {len(doc.questions)}"
                )
            for index, item in enumerate(doc.questions, start=1):
                phrase = _meta_question_reason(item.question)
                if phrase:
                    raise ValueError(
                        f"question {index} refers to the document ({phrase!r}); "
                        "ask about the subject and make the question stand alone"
                    )
            doc = _shuffle_options(doc, lesson.id)
            return GeneratedQuiz(
                doc=doc,
                prompt_version=PROMPT_VERSION,
                model=result.model,
                tokens_in=result.tokens_in,
                tokens_out=result.tokens_out,
            )
        except (ValidationError, ValueError, AIProviderError) as exc:
            last_error = exc
            retry_reason = _describe(exc)

    raise QuizGenerationError(
        f"Quiz generation failed after {attempt} attempts: {retry_reason}"
    ) from last_error
