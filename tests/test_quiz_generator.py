import pytest

from dashboard.ai.provider import AIResult
from dashboard.models import Lesson
from dashboard.services.quiz_generator import (
    PROMPT_VERSION,
    QuizGenerationError,
    generate_quiz,
)


class SequenceProvider:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls: list[tuple[str, str]] = []

    def complete_json(self, *, system: str, user: str) -> AIResult:
        self.calls.append((system, user))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return AIResult(data=response, model="fake-model", tokens_in=90, tokens_out=40)


def question(index: int = 1, **overrides) -> dict:
    data = {
        "question": f"Question {index}?",
        "options": ["Option A", "Option B", "Option C", "Option D"],
        "correct_index": 1,
        "correct_explanation": "B is right because of the source.",
        "incorrect_explanation": "The other options contradict the source.",
        "difficulty": "medium",
    }
    data.update(overrides)
    return data


def quiz(*questions: dict) -> dict:
    return {"questions": list(questions)}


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
    "question_count": 2,
}


def test_successful_generation_returns_validated_quiz():
    provider = SequenceProvider([quiz(question(1), question(2))])

    result = generate_quiz(provider, LESSON, **ARGS)

    assert result.prompt_version == PROMPT_VERSION
    assert len(result.doc.questions) == 2
    assert (result.tokens_in, result.tokens_out) == (90, 40)


def test_prompt_contains_source_count_and_difficulty():
    provider = SequenceProvider([quiz(question(1), question(2))])

    generate_quiz(provider, LESSON, **ARGS, difficulty="easy")

    system, user = provider.calls[0]
    assert "AlmaBetter" in system
    assert "Python is a programming language." in user
    assert "Question count: 2" in user
    assert "Difficulty: easy" in user


def test_source_text_overrides_lesson_content():
    provider = SequenceProvider([quiz(question(1), question(2))])

    generate_quiz(provider, LESSON, **ARGS, source_text="Notion body text")

    user = provider.calls[0][1]
    assert "Notion body text" in user
    assert "Python is a programming language." not in user


def test_three_options_are_rejected_and_retried():
    bad = question(1, options=["A", "B", "C"])
    provider = SequenceProvider([quiz(bad, question(2)), quiz(question(1), question(2))])

    result = generate_quiz(provider, LESSON, **ARGS)

    assert len(result.doc.questions) == 2
    assert len(provider.calls) == 2
    assert "failed validation" in provider.calls[1][1]


def test_duplicate_options_are_rejected():
    provider = SequenceProvider(
        [
            quiz(question(1, options=["A", "A", "C", "D"]), question(2)),
            quiz(question(1), question(2)),
        ]
    )

    result = generate_quiz(provider, LESSON, **ARGS)
    assert len(result.doc.questions) == 2


def test_wrong_question_count_is_retried():
    provider = SequenceProvider([quiz(question(1)), quiz(question(1), question(2))])

    result = generate_quiz(provider, LESSON, **ARGS)

    assert len(result.doc.questions) == 2
    assert len(provider.calls) == 2


def test_two_invalid_attempts_raise():
    bad = quiz(question(1, correct_index=4), question(2))
    provider = SequenceProvider([bad, bad])

    with pytest.raises(QuizGenerationError):
        generate_quiz(provider, LESSON, **ARGS)

    assert len(provider.calls) == 2


def test_case_and_quote_variants_are_rejected():
    padded = question(1, options=["True", '"True"', "true", "TRUE"])
    provider = SequenceProvider(
        [quiz(padded, question(2)), quiz(question(1), question(2))]
    )

    result = generate_quiz(provider, LESSON, **ARGS)

    assert len(result.doc.questions) == 2
    assert len(provider.calls) == 2
    assert "genuinely different" in provider.calls[1][1]
    assert "errors.pydantic.dev" not in provider.calls[1][1]


def test_prompt_forbids_true_false_questions():
    provider = SequenceProvider([quiz(question(1), question(2))])

    generate_quiz(provider, LESSON, **ARGS)

    system = provider.calls[0][0].lower()
    assert "never write true/false" in system


def test_options_are_shuffled_with_the_correct_answer():
    provider = SequenceProvider([quiz(question(1), question(2))])

    result = generate_quiz(provider, LESSON, **ARGS)

    for item in result.doc.questions:
        assert item.options[item.correct_index] == "Option B"
        assert set(item.options) == {"Option A", "Option B", "Option C", "Option D"}


def test_shuffle_is_deterministic_for_the_same_quiz():
    first = generate_quiz(
        SequenceProvider([quiz(question(1), question(2))]), LESSON, **ARGS
    )
    second = generate_quiz(
        SequenceProvider([quiz(question(1), question(2))]), LESSON, **ARGS
    )

    assert [q.options for q in first.doc.questions] == [
        q.options for q in second.doc.questions
    ]
    assert [q.correct_index for q in first.doc.questions] == [
        q.correct_index for q in second.doc.questions
    ]


def test_difficulty_labels_are_normalized():
    provider = SequenceProvider(
        [quiz(question(1, difficulty="Beginner"), question(2, difficulty="hard"))]
    )

    result = generate_quiz(provider, LESSON, **ARGS)

    assert [q.difficulty for q in result.doc.questions] == ["easy", "hard"]
