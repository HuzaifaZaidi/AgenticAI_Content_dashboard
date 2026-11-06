import json

from dashboard.models import Lesson, LessonActivity, LessonSource
from dashboard.services.sources import (
    SourceResolver,
    extract_html,
    extract_notebook,
    extract_notion,
)


class FakeFetcher:
    def __init__(
        self,
        colab=None,
        gist=None,
        notion=None,
        html=None,
        colab_error=None,
    ):
        self.colab = colab
        self.gist = gist
        self.notion = notion
        self.html = html
        self.colab_error = colab_error

    def get(self, url):
        if "drive.google.com" in url:
            if self.colab_error is not None:
                raise self.colab_error
            return self.colab or ""
        if "gist.githubusercontent.com" in url:
            return self.gist or ""
        return self.html or ""

    def post_json(self, url, payload):
        if self.notion is not None:
            return self.notion
        return {"recordMap": {"block": {}}}


def test_notebook_extracts_markdown_and_code():
    payload = json.dumps(
        {
            "cells": [
                {"cell_type": "markdown", "source": ["# Title\n", "Body"]},
                {"cell_type": "code", "source": ["x = 1"]},
            ]
        }
    )

    text = extract_notebook(payload)

    assert "# Title" in text
    assert "x = 1" in text
    assert "```" in text


def test_notebook_strips_colab_badge():
    payload = json.dumps(
        {
            "cells": [
                {
                    "cell_type": "markdown",
                    "source": [
                        '<a href="https://colab.research.google.com/x">badge</a># Title'
                    ],
                }
            ]
        }
    )

    text = extract_notebook(payload)

    assert "https://colab.research.google.com" not in text
    assert "badge" not in text
    assert "# Title" in text


def test_notion_extracts_headings_lists_and_children():
    record = {
        "recordMap": {
            "block": {
                "page-id": {
                    "value": {
                        "value": {
                            "type": "page",
                            "content": ["h1", "p1"],
                            "properties": {"title": [["Lesson Title"]]},
                        }
                    }
                },
                "h1": {
                    "value": {
                        "value": {
                            "type": "header",
                            "content": [],
                            "properties": {"title": [["Learning Objective"]]},
                        }
                    }
                },
                "p1": {
                    "value": {
                        "value": {
                            "type": "text",
                            "content": [],
                            "properties": {"title": [["Imagine a database."]]},
                        }
                    }
                },
            }
        }
    }

    text = extract_notion(record, "page-id")

    assert "Lesson Title" in text
    assert "# Learning Objective" in text
    assert "Imagine a database." in text


def test_extract_html_strips_scripts_and_styles():
    text = extract_html(
        "<html><head><style>.x{}</style></head>"
        "<body><script>alert(1)</script><p>Hello &amp; welcome</p></body></html>"
    )

    assert "Hello & welcome" in text
    assert "alert" not in text
    assert ".x" not in text


def test_unpublished_notion_is_reported_not_text():
    fetcher = FakeFetcher(notion={"recordMap": {"__version__": 3}})
    lesson = Lesson(
        id=1,
        chapter_id=1,
        name="L",
        content="",
        sources=(LessonSource("notion", "3801a19a561780cf95d5e862b2f2fe85"),),
    )

    resolved = SourceResolver(fetcher=fetcher).resolve(lesson)

    assert resolved is not None
    assert resolved.kind == "notion"
    assert resolved.published is False
    assert resolved.text == ""
    assert resolved.url == (
        "https://www.notion.so/3801a19a-5617-80cf-95d5-e862b2f2fe85"
    )


def test_resolver_prefers_links_then_markdown():
    content_lesson = Lesson(
        id=1,
        chapter_id=1,
        name="L",
        content="# Markdown",
        sources=(
            LessonSource(
                "colab", "https://colab.research.google.com/drive/abc"
            ),
        ),
    )
    assert (
        SourceResolver(fetcher=FakeFetcher(colab="notebook"))
        .resolve(content_lesson)
        .kind
        == "colab"
    )

    source_lesson = Lesson(
        id=2,
        chapter_id=1,
        name="L",
        content="",
        sources=(
            LessonSource(
                "colab", "https://colab.research.google.com/drive/abc"
            ),
            LessonSource("gist", "https://gist.github.com/u/abc.js"),
        ),
    )
    resolved = SourceResolver(
        fetcher=FakeFetcher(colab="colab text", gist="gist text")
    ).resolve(source_lesson)

    assert resolved.kind == "colab"
    assert resolved.text == "colab text"


def test_resolver_falls_back_to_markdown_when_link_fails():
    lesson = Lesson(
        id=1,
        chapter_id=1,
        name="L",
        content="# Markdown body",
        sources=(
            LessonSource(
                "colab", "https://colab.research.google.com/drive/abc"
            ),
        ),
    )

    resolved = SourceResolver(
        fetcher=FakeFetcher(colab_error=RuntimeError("boom"))
    ).resolve(lesson)

    assert resolved.kind == "reading"
    assert resolved.text == "# Markdown body"


def test_resolver_falls_back_to_markdown_when_link_is_unpublished():
    lesson = Lesson(
        id=1,
        chapter_id=1,
        name="L",
        content="# Markdown body",
        sources=(LessonSource("notion", "3801a19a561780cf95d5e862b2f2fe85"),),
    )

    resolved = SourceResolver(fetcher=FakeFetcher()).resolve(lesson)

    assert resolved.kind == "reading"


def test_failing_source_falls_through_and_text_is_capped():
    fetcher = FakeFetcher(
        colab_error=RuntimeError("boom"), gist="x" * 50_000
    )
    lesson = Lesson(
        id=1,
        chapter_id=1,
        name="L",
        content="",
        sources=(
            LessonSource(
                "colab", "https://colab.research.google.com/drive/abc"
            ),
            LessonSource("gist", "https://gist.github.com/u/abc.js"),
        ),
    )

    resolved = SourceResolver(fetcher=fetcher).resolve(lesson)

    assert resolved is not None
    assert resolved.kind == "gist"
    assert len(resolved.text) == 40_000


def test_activity_text_is_the_last_resort():
    lesson = Lesson(id=1, chapter_id=1, name="L", content="", sources=())
    activities = [
        LessonActivity(kind="assignment", title="A", detail="Build a calculator.")
    ]

    resolved = SourceResolver(fetcher=FakeFetcher()).resolve(lesson, activities)

    assert resolved is not None
    assert resolved.kind == "activity"
    assert resolved.text == "Build a calculator."


def test_html_source_uses_the_configured_base():
    lesson = Lesson(
        id=1,
        chapter_id=1,
        name="L",
        content="",
        sources=(LessonSource("html", "colab_1.html"),),
    )
    resolver = SourceResolver(
        fetcher=FakeFetcher(html="<p>HTML lesson</p>"),
        html_base="https://cdn.test/html",
    )

    resolved = resolver.resolve(lesson)

    assert resolved.kind == "html"
    assert resolved.text == "HTML lesson"
    assert resolved.url == "https://cdn.test/html/colab_1.html"


def test_reading_source_is_capped_at_40000_characters():
    lesson = Lesson(id=1, chapter_id=1, name="Long", content="y" * 50_000)

    resolved = SourceResolver().resolve(lesson)

    assert resolved is not None
    assert len(resolved.text) == 40_000
