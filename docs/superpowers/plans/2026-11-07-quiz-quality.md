# Quiz Quality Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make generated quizzes test lesson concepts, not the lesson document, and let the two explanations share one text.

**Architecture:** A new prompt version (`quiz_v3`) carries the rules. A pure validation function in the quiz workflow rejects document-referential questions and feeds the reason into the existing one-retry loop. The source cap rises to 40,000 characters in both places it is applied. The quiz view stops repeating an identical explanation.

**Tech Stack:** Python 3.12, Pydantic, pytest, Streamlit (`AppTest`).

**Spec:** `docs/superpowers/specs/2026-11-07-quiz-quality-design.md`

## Global Constraints

- Source databases stay read-only; this change touches none of them.
- Do not commit without the user's approval. Tell the user which files are being committed first.
- Every new behavior gets a failing test first; run the full suite before claiming done.
- `PROMPT_VERSION` must equal the prompt file's version: `quiz_v3`.
- The source cap must be 40,000 in both `services/sources.py` and `services/quiz_generator.py`.

## Review Focus

- A legitimate question that uses a topic word from the blocklist ("primary goal", "module") must still pass; only document-referential wording is rejected.
- A quiz whose explanations are identical must render one caption; a quiz with different explanations must render both.
- A source of exactly 40,000 characters must not be truncated; 40,001 must become 40,000.
- The retry prompt must contain the matched phrase, so the model can correct itself.
- Two failing attempts must surface a `QuizGenerationError`, never a partial quiz.

---

### Task 1: Prompt v3 and version bump

**Files:**
- Create: `prompts/quiz_v3.md`
- Modify: `src/dashboard/services/quiz_generator.py:21-22`
- Test: `tests/test_quiz_generator.py`

**Interfaces:**
- Consumes: nothing new.
- Produces: `PROMPT_VERSION == "quiz_v3"`; `load_prompt()` reads `prompts/quiz_v3.md` and returns `(system, Template)`.

- [ ] **Step 1: Write the failing test**

Add to `tests/test_quiz_generator.py` (import `load_prompt` from the module):

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/Scripts/python.exe -m pytest tests/test_quiz_generator.py::test_prompt_is_v3_and_forbids_document_questions -v`
Expected: FAIL with `assert 'quiz_v2' == 'quiz_v3'`.

- [ ] **Step 3: Create `prompts/quiz_v3.md` and update the constants**

Copy the `quiz_v2` structure. Keep every existing rule (grounding, four distinct options, no true/false, one correct 0-based index, both explanations non-empty, difficulty, source-is-data, JSON shape). Add to the System rules:

```
- Test the subject the source teaches, not the source itself.
- Ignore navigation and meta material: session flow, agenda, learning
  objectives, theme, primary goals, "what did we learn", summaries, activity
  instructions, and instructor notes. It is not quiz content.
- Never ask what the lesson, module, chapter, session, source, instructor, or
  "learners" say, mention, name, list, emphasise, or are organised around.
- Every question must stand alone: a learner who has never seen the lesson can
  read and answer it. Never write "according to the lesson", "in this session",
  "the module", "the source", "as shown", or similar.
- Ask about the concept itself: what it is, why it matters, how two concepts
  differ, which concept fits a situation, and what follows from it.
- Mix concept questions with applied scenarios. A scenario is a short realistic
  situation answerable from the source; do not invent facts.
- Explanations explain the subject, not the document. Avoid "the lesson
  says/states/lists" and similar wording; where a source reference is truly
  unavoidable, keep it neutral.
- `correct_explanation` and `incorrect_explanation` may be identical when one
  explanation covers why the answer is right and why the others are wrong. Do
  not manufacture a difference.
```

Then in `src/dashboard/services/quiz_generator.py`:

```python
PROMPT_VERSION = "quiz_v3"
PROMPT_PATH = Path(__file__).resolve().parents[3] / "prompts" / "quiz_v3.md"
```

- [ ] **Step 4: Run the quiz tests**

Run: `.venv/Scripts/python.exe -m pytest tests/test_quiz_generator.py -q`
Expected: PASS (all existing tests plus the new one).

- [ ] **Step 5: Stage the change, do not commit**

Run: `git add prompts/quiz_v3.md src/dashboard/services/quiz_generator.py tests/test_quiz_generator.py`
Tell the user the files and the proposed commit message; wait for approval before committing.

---

### Task 2: Document-reference guard

**Files:**
- Modify: `src/dashboard/services/quiz_generator.py`
- Test: `tests/test_quiz_generator.py`

**Interfaces:**
- Consumes: `QuizDoc`, `QuizQuestion` from `dashboard.ai.schemas`; the existing retry loop.
- Produces: `_meta_question_reason(question: str) -> str | None` (module-private, pure).

- [ ] **Step 1: Write the failing tests**

Add to `tests/test_quiz_generator.py`:

```python
import pytest  # already imported
from dashboard.services.quiz_generator import _meta_question_reason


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
    ],
)
def test_concept_questions_are_allowed(text):
    assert _meta_question_reason(text) is None


def test_meta_question_is_retried_with_the_reason():
    bad = question(1, question="According to the lesson, what is a metric?")
    provider = SequenceProvider([quiz(bad, question(2)), quiz(question(1), question(2))])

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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_quiz_generator.py -q`
Expected: FAIL with `ImportError: cannot import name '_meta_question_reason'`.

- [ ] **Step 3: Implement the guard in `quiz_generator.py`**

Add `import re` and a module-level tuple of compiled patterns. Return the matched text for the first pattern that hits, else `None`.

```python
_META_PATTERNS = (
    re.compile(
        r"according to the (lesson|source|module|chapter|session|instructor)\b",
        re.I,
    ),
    re.compile(
        r"\bthe (lesson|module|chapter|session|source|instructor) "
        r"(says|states|mentions|describes|lists|names|defines|"
        r"emphasi[sz]es|explains|covers|is summari[sz]ed)\b",
        re.I,
    ),
    re.compile(
        r"\b(in|from) (this|the) (lesson|module|chapter|session|source)\b", re.I
    ),
    re.compile(r"\b(learning objective|session flow)\b", re.I),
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
```

In `generate_quiz`, after the question-count check and before `_shuffle_options`:

```python
for index, item in enumerate(doc.questions, start=1):
    phrase = _meta_question_reason(item.question)
    if phrase:
        raise ValueError(
            f"question {index} refers to the document ({phrase!r}); "
            "ask about the subject and make the question stand alone"
        )
```

The existing `except (ValidationError, ValueError, AIProviderError)` catches this and retries once.

- [ ] **Step 4: Run the quiz tests**

Run: `.venv/Scripts/python.exe -m pytest tests/test_quiz_generator.py -q`
Expected: PASS.

- [ ] **Step 5: Stage the change, do not commit**

Run: `git add src/dashboard/services/quiz_generator.py tests/test_quiz_generator.py`
Tell the user; wait for approval.

---

### Task 3: Raise the source cap to 40,000

**Files:**
- Modify: `src/dashboard/services/sources.py:29`
- Modify: `src/dashboard/services/quiz_generator.py:23`
- Test: `tests/test_sources.py`, `tests/test_quiz_generator.py`

**Interfaces:**
- Consumes: `SourceResolver.resolve(lesson, activities)`; `generate_quiz(..., source_text=...)`.
- Produces: both caps are `40_000`.

- [ ] **Step 1: Write the failing tests**

In `tests/test_quiz_generator.py`:

```python
def test_long_source_is_capped_at_40000_characters():
    provider = SequenceProvider([quiz(question(1), question(2))])

    generate_quiz(provider, LESSON, **ARGS, source_text="x" * 50_000)

    user = provider.calls[0][1]
    assert "x" * 40_000 in user
    assert "x" * 40_001 not in user
```

In `tests/test_sources.py`, add a resolver test using the existing fetcher pattern (a lesson whose `content` is 50,000 characters, no sources):

```python
def test_reading_source_is_capped_at_40000_characters():
    lesson = Lesson(id=1, chapter_id=1, name="Long", content="y" * 50_000)

    resolved = SourceResolver().resolve(lesson)

    assert resolved is not None
    assert len(resolved.text) == 40_000
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_quiz_generator.py::test_long_source_is_capped_at_40000_characters tests/test_sources.py::test_reading_source_is_capped_at_40000_characters -v`
Expected: FAIL (40,001 characters present / length is 20,000).

- [ ] **Step 3: Change both constants**

In `src/dashboard/services/sources.py`:

```python
MAX_SOURCE_CHARS = 40_000
```

In `src/dashboard/services/quiz_generator.py`:

```python
MAX_CONTENT_CHARS = 40_000
```

- [ ] **Step 4: Run the affected tests**

Run: `.venv/Scripts/python.exe -m pytest tests/test_sources.py tests/test_quiz_generator.py -q`
Expected: PASS.

- [ ] **Step 5: Stage the change, do not commit**

Run: `git add src/dashboard/services/sources.py src/dashboard/services/quiz_generator.py tests/test_sources.py tests/test_quiz_generator.py`
Tell the user; wait for approval.

---

### Task 4: Show an identical explanation once

**Files:**
- Modify: `src/dashboard/ui/curriculum.py:77-89`
- Create: `tests/test_quiz_view.py`
- Modify: `notes.md`

**Interfaces:**
- Consumes: `render_quiz(doc)`, where `doc.questions` items expose `question`, `options`, `correct_index`, `correct_explanation`, `incorrect_explanation`, `difficulty`.
- Produces: `render_quiz` emits one `st.caption` for identical explanations, two when they differ.

- [ ] **Step 1: Write the failing test**

Create `tests/test_quiz_view.py`:

```python
from types import SimpleNamespace

import pytest
from streamlit.testing.v1 import AppTest


def _render(doc):
    # AppTest executes this function's source in a fresh script namespace,
    # so the import and the doc must come through the function itself.
    from dashboard.ui.curriculum import render_quiz

    render_quiz(doc)


def _doc(correct: str, incorrect: str):
    return SimpleNamespace(
        questions=[
            SimpleNamespace(
                question="What is a KPI?",
                options=["A", "B", "C", "D"],
                correct_index=0,
                correct_explanation=correct,
                incorrect_explanation=incorrect,
                difficulty="easy",
            )
        ]
    )


@pytest.mark.parametrize(
    ("correct", "incorrect", "expected"),
    [
        ("A KPI measures progress toward a goal.", "A KPI measures progress toward a goal.", 1),
        ("A KPI measures progress toward a goal.", "The others are activities.", 2),
    ],
)
def test_identical_explanations_render_once(correct, incorrect, expected):
    doc = _doc(correct, incorrect)

    app = AppTest.from_function(_render, args=(doc,)).run()

    captions = [c.value for c in app.caption if c.value.startswith("If ")]
    assert len(captions) == expected
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/Scripts/python.exe -m pytest tests/test_quiz_view.py -v`
Expected: FAIL on the identical case (`2 == 1`).

- [ ] **Step 3: Implement the conditional caption**

In `render_quiz` (`src/dashboard/ui/curriculum.py`):

```python
st.caption(f"If correct: {question.correct_explanation}")
if question.incorrect_explanation.strip() != question.correct_explanation.strip():
    st.caption(f"If incorrect: {question.incorrect_explanation}")
```

- [ ] **Step 4: Run tests**

Run: `.venv/Scripts/python.exe -m pytest tests/test_quiz_view.py -q`
Expected: PASS.

- [ ] **Step 5: Record the decision in `notes.md`**

Add to the decision log:

```
| D-031 | 2026-11-07 | Quiz prompts test the subject, not the document; document-referential questions are rejected and retried; explanations avoid lesson references where possible and may be identical; source cap is 40,000 characters | Live quizzes asked what the lesson/agenda said instead of testing concepts. Prompt-only could drift, so questions are validated. Explanations stay prompt-guided because a hard ban can block lessons where a reference is unavoidable |
```

- [ ] **Step 6: Run the full suite**

Run: `.venv/Scripts/python.exe -m pytest -q`
Expected: all tests pass.

- [ ] **Step 7: Stage the change, do not commit**

Run: `git add src/dashboard/ui/curriculum.py tests/test_quiz_view.py notes.md`
Tell the user; wait for approval. Offer one commit for all four tasks with message `Improve quiz quality: concept questions, no document references`.
