"""Export generated artifacts.

HTML: a standalone document with the sanitized lesson body.
Quiz: the TMC `.xlsx` format the platform imports.
"""

from __future__ import annotations

import html as html_module
import re
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font

from dashboard.ai.schemas import QuizDoc
from dashboard.services.html_sanitizer import sanitize_html

TMC_HEADERS = [
    "Group",
    "Type",
    "Question",
    "CorAns",
    "Answer1",
    "Answer2",
    "Answer3",
    "Answer4",
    "Answer5",
    "Answer6",
    "Answer7",
    "CorrectExplanation",
    "IncorrectExplanation",
    "AllowComments",
    "ReferenceID",
    "AllowPartial",
    "AllowMisspell",
    "ShuffleAnswers",
    "QuesID",
    "Tags",
]

DANGEROUS_PREFIXES = ("=", "+", "-", "@")


def safe_filename(name: str, suffix: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return f"{slug or 'lesson'}{suffix}"


def _xml_safe(text: str) -> str:
    return "".join(
        char
        for char in text
        if char in "\n\t" or ord(char) >= 32
    )


def _write_cell(worksheet, row: int, column: int, value) -> None:
    if isinstance(value, str):
        value = _xml_safe(value)
    cell = worksheet.cell(row=row, column=column, value=value)
    # A leading = + - @ makes Excel treat the content as a formula or command.
    # Force those cells to be stored as text.
    if isinstance(value, str) and value.startswith(DANGEROUS_PREFIXES):
        cell.data_type = "s"


def build_lesson_html(title: str, body_html: str) -> str:
    body = sanitize_html(body_html)
    safe_title = html_module.escape(title)
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{safe_title}</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; line-height: 1.6;
           max-width: 760px; margin: 0 auto; padding: 2rem 1rem; color: #1f2733; }}
    h1, h2, h3 {{ line-height: 1.25; }}
    pre {{ background: #f4f6f8; padding: 1rem; overflow-x: auto; border-radius: 6px; }}
    code {{ font-family: ui-monospace, SFMono-Regular, Consolas, monospace; }}
    blockquote {{ border-left: 4px solid #d0d7de; margin-left: 0; padding-left: 1rem; }}
    table {{ border-collapse: collapse; width: 100%; }}
    th, td {{ border: 1px solid #d0d7de; padding: .5rem; text-align: left; }}
  </style>
</head>
<body>
<main>
{body}
</main>
</body>
</html>
"""


def build_quiz_workbook(lesson_name: str, doc: QuizDoc) -> bytes:
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Quiz"

    for column, header in enumerate(TMC_HEADERS, start=1):
        _write_cell(worksheet, 1, column, header)
        worksheet.cell(row=1, column=column).font = Font(bold=True)

    for row_number, question in enumerate(doc.questions, start=2):
        values = [
            lesson_name,
            "TMC",
            question.question,
            question.correct_index + 1,
            *question.options,
            "",  # Answer5
            "",  # Answer6
            "",  # Answer7
            question.correct_explanation,
            question.incorrect_explanation,
            "",  # AllowComments
            "",  # ReferenceID
            "",  # AllowPartial
            "",  # AllowMisspell
            "",  # ShuffleAnswers
            "",  # QuesID
            "",  # Tags
        ]
        for column, value in enumerate(values, start=1):
            _write_cell(worksheet, row_number, column, value)

    worksheet.freeze_panes = "A2"
    worksheet.column_dimensions["A"].width = 28
    worksheet.column_dimensions["C"].width = 60
    worksheet.column_dimensions["L"].width = 50
    worksheet.column_dimensions["M"].width = 50

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
