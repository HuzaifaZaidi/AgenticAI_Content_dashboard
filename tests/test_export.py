from io import BytesIO

from openpyxl import load_workbook

from dashboard.ai.schemas import QuizDoc
from dashboard.services.export_service import (
    TMC_HEADERS,
    build_lesson_html,
    build_quiz_workbook,
    safe_filename,
)


def quiz_doc() -> QuizDoc:
    return QuizDoc.model_validate(
        {
            "questions": [
                {
                    "question": "What is Python?",
                    "options": ["A language", "A snake", "A car", "A planet"],
                    "correct_index": 0,
                    "correct_explanation": "The lesson says so.",
                    "incorrect_explanation": "The lesson does not say that.",
                    "difficulty": "easy",
                },
                {
                    "question": "Which output does print('hi') show?",
                    "options": ["hi", "print", "hello", "None"],
                    "correct_index": 0,
                    "correct_explanation": "print shows its argument.",
                    "incorrect_explanation": "Only the argument is shown.",
                    "difficulty": "medium",
                },
            ]
        }
    )


def load_rows(data: bytes):
    return list(load_workbook(BytesIO(data)).active.iter_rows(values_only=True))


def test_tmc_headers_match_the_platform_format():
    rows = load_rows(build_quiz_workbook("Lesson", quiz_doc()))

    assert rows[0] == tuple(TMC_HEADERS)
    assert len(TMC_HEADERS) == 20


def test_rows_map_to_tmc_columns():
    rows = load_rows(build_quiz_workbook("Intro to Python", quiz_doc()))
    first = rows[1]

    assert first[0] == "Intro to Python"
    assert first[1] == "TMC"
    assert first[2] == "What is Python?"
    assert first[3] == 1  # 1-based correct answer
    assert first[4:8] == ("A language", "A snake", "A car", "A planet")
    assert first[8:11] == (None, None, None)
    assert first[11] == "The lesson says so."
    assert first[12] == "The lesson does not say that."


def test_formula_like_text_is_stored_as_text():
    doc = QuizDoc.model_validate(
        {
            "questions": [
                {
                    "question": "=HYPERLINK(\"http://x\")",
                    "options": ["+cmd", "-1", "@x", "safe"],
                    "correct_index": 3,
                    "correct_explanation": "=SUM(1)",
                    "incorrect_explanation": "+1",
                    "difficulty": "hard",
                }
            ]
        }
    )

    data = build_quiz_workbook("Lesson", doc)
    worksheet = load_workbook(BytesIO(data)).active

    for cell in ("C2", "E2", "F2", "G2", "L2", "M2"):
        assert worksheet[cell].data_type == "s", cell
        assert str(worksheet[cell].value).startswith(("=", "+", "-", "@"))


def test_html_export_is_standalone_and_sanitized():
    html = build_lesson_html("Intro <Python>", "<p>Hello</p><script>alert(1)</script>")

    assert html.startswith("<!doctype html>")
    assert "<title>Intro &lt;Python&gt;</title>" in html
    assert "Hello" in html
    assert "<script" not in html


def test_filenames_are_safe():
    assert safe_filename("Intro to Python & ML!", ".html") == "intro-to-python-ml.html"
    assert safe_filename("   ", ".xlsx") == "lesson.xlsx"
    assert safe_filename("../../etc/passwd", ".html") == "etc-passwd.html"
