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
        (
            "A KPI measures progress toward a goal.",
            "A KPI measures progress toward a goal.",
            1,
        ),
        ("A KPI measures progress toward a goal.", "The others are activities.", 2),
    ],
)
def test_identical_explanations_render_once(correct, incorrect, expected):
    doc = _doc(correct, incorrect)

    app = AppTest.from_function(_render, args=(doc,)).run()

    captions = [c.value for c in app.caption if c.value.startswith("If ")]
    assert len(captions) == expected
