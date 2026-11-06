import pytest

from dashboard.ai.provider import AIResult
from dashboard.models import Lesson
from dashboard.services.quiz_generator import (
    PROMPT_VERSION,
    QuizGenerationError,
    _meta_question_reason,
    generate_quiz,
    load_prompt,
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


def test_long_source_is_capped_at_40000_characters():
    provider = SequenceProvider([quiz(question(1), question(2))])

    generate_quiz(provider, LESSON, **ARGS, source_text="x" * 50_000)

    user = provider.calls[0][1]
    assert "x" * 40_000 in user
    assert "x" * 40_001 not in user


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


@pytest.mark.parametrize(
    "text",
    [
        "According to the lesson, what are business metrics?",
        "Which question does the lesson say business metrics answer?",
        "The module’s theme is summarized by which idea?",
        "Under the Primary Goal, learners should be able to differentiate what?",
        "Which group is explicitly named as types of business metrics?",
        "By the end of the module, learners should be equipped to do what?",
        "What does the session flow list first?",
        "What did we learn about dashboards?",
        "What are the learning objectives of this lesson?",
        "What does the session agenda list first?",
        "What does the document say about metrics?",
    ],
)
def test_document_questions_are_rejected(text):
    assert _meta_question_reason(text) is not None


@pytest.mark.parametrize(
    "text",
    [
        "What is a business metric?",
        "What is the primary goal of a KPI?",
        "A team’s ad spend doubled but sign-ups stayed flat. Which metric best "
        "shows whether the campaign worked?",
        "How does a KPI differ from a general metric?",
        "According to the data, which metric grew fastest?",
        "What does the module define when imported?",
        "Which topics does the module cover?",
        "What is stored in the session cookie?",
        "Which variable is read from the source file?",
    ],
)
def test_concept_questions_are_allowed(text):
    assert _meta_question_reason(text) is None


def test_meta_question_is_retried_with_the_reason():
    bad = question(1, question="According to the lesson, what is a metric?")
    provider = SequenceProvider(
        [quiz(bad, question(2)), quiz(question(1), question(2))]
    )

    result = generate_quiz(provider, LESSON, **ARGS)

    assert len(result.doc.questions) == 2
    assert len(provider.calls) == 2
    assert "refers to the document" in provider.calls[1][1]
    assert "According to the lesson" in provider.calls[1][1]


def test_two_meta_attempts_raise():
    bad = quiz(question(1, question="The lesson states what?"), question(2))
    provider = SequenceProvider([bad, bad])

    with pytest.raises(QuizGenerationError):
        generate_quiz(provider, LESSON, **ARGS)


def test_prompt_is_v3_and_forbids_document_questions():
    assert PROMPT_VERSION == "quiz_v3"
    system, _ = load_prompt()
    lowered = system.lower()
    assert "session flow" in lowered
    assert "learning objective" in lowered
    assert "according to the lesson" in lowered
    assert "learners should" in lowered
    assert "stand alone" in lowered
    assert "scenario" in lowered
    assert "explanations" in lowered
    assert "may be identical" in lowered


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
