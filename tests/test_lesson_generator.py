import pytest

from dashboard.ai.provider import AIResult, AITimeoutError
from dashboard.models import Lesson
from dashboard.services.lesson_generator import (
    MAX_CONTENT_CHARS,
    PROMPT_VERSION,
    GeneratedLesson,
    GenerationError,
    generate_lesson,
)


class SequenceProvider:
    """Returns queued results or raises queued exceptions, in order."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls: list[tuple[str, str]] = []

    def complete_json(self, *, system: str, user: str) -> AIResult:
        self.calls.append((system, user))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return AIResult(data=response, model="fake-model", tokens_in=100, tokens_out=50)


def payload(**overrides) -> dict:
    data = {
        "title": "Intro to Python",
        "objectives": ["Explain what Python is"],
        "sections": [{"heading": "What is Python?", "body_html": "<p>Python is a language.</p>"}],
        "key_takeaways": ["Python is readable"],
        "full_html": "<p>Python is a language.</p>",
    }
    data.update(overrides)
    return data


LESSON = Lesson(
    id=1,
    chapter_id=1,
    name="Intro to Python",
    content="### Source\n\nPython is a programming language.",
)
ARGS = {
    "track_name": "Data Science",
    "module_name": "Python Foundations",
    "chapter_name": "Python Basics",
}


def test_successful_generation_returns_validated_doc():
    provider = SequenceProvider([payload()])

    result = generate_lesson(provider, LESSON, **ARGS)

    assert isinstance(result, GeneratedLesson)
    assert result.doc.title == "Intro to Python"
    assert result.prompt_version == PROMPT_VERSION
    assert (result.tokens_in, result.tokens_out) == (100, 50)


def test_prompt_contains_source_and_position():
    provider = SequenceProvider([payload()])

    generate_lesson(provider, LESSON, **ARGS)

    system, user = provider.calls[0]
    assert "AlmaBetter" in system
    assert "Python is a programming language." in user
    assert "Data Science" in user
    assert "Python Basics" in user


def test_output_is_sanitized():
    unsafe = payload(
        sections=[{"heading": "H", "body_html": '<p>Ok</p><script>alert(1)</script>'}],
        full_html='<p>Ok</p><iframe src="https://x"></iframe>',
    )
    provider = SequenceProvider([unsafe])

    result = generate_lesson(provider, LESSON, **ARGS)

    assert "<script" not in result.doc.sections[0].body_html
    assert "<iframe" not in result.doc.full_html


def test_invalid_output_is_retried_once():
    provider = SequenceProvider([{"title": ""}, payload()])

    result = generate_lesson(provider, LESSON, **ARGS)

    assert result.doc.title == "Intro to Python"
    assert len(provider.calls) == 2
    assert "failed validation" in provider.calls[1][1]


def test_two_invalid_outputs_raise_generation_error():
    provider = SequenceProvider([{"title": ""}, {"title": ""}])

    with pytest.raises(GenerationError):
        generate_lesson(provider, LESSON, **ARGS)

    assert len(provider.calls) == 2


def test_timeout_is_retried_once():
    provider = SequenceProvider([AITimeoutError("slow"), payload()])

    result = generate_lesson(provider, LESSON, **ARGS)

    assert result.doc.title == "Intro to Python"
    assert len(provider.calls) == 2


def test_source_text_overrides_lesson_content():
    provider = SequenceProvider([payload()])

    generate_lesson(
        provider,
        LESSON,
        **ARGS,
        source_text="Notion extracted body text",
    )

    user = provider.calls[0][1]
    assert "Notion extracted body text" in user
    assert "Python is a programming language." not in user


def test_long_lesson_content_is_truncated():
    long_lesson = Lesson(
        id=2,
        chapter_id=1,
        name="Long",
        content="A" * MAX_CONTENT_CHARS + "ZZZ_TAIL",
    )
    provider = SequenceProvider([payload()])

    generate_lesson(provider, long_lesson, **ARGS)

    assert "ZZZ_TAIL" not in provider.calls[0][1]
