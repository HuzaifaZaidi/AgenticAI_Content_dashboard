"""Resolve lesson content from the stored source links.

Order: Markdown -> Colab -> Gist -> Notion -> HTML -> activity text.

Only the stored source URLs are fetched. A fetch failure falls through to the
next source. An unpublished Notion page is reported, never silently treated as
empty content.
"""

from __future__ import annotations

import html
import json
import re
import urllib.request
from collections.abc import Sequence
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Protocol
from urllib.parse import urlparse

from dashboard.models import Lesson, LessonActivity

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)
MAX_BYTES = 8_000_000
MAX_SOURCE_CHARS = 20_000
COLAB_BADGE = re.compile(
    r'<a href="https://colab\.research\.google\.com/.*?</a>', re.S
)


@dataclass(frozen=True)
class ResolvedSource:
    kind: str
    text: str
    url: str = ""
    published: bool = True


class SourceFetcher(Protocol):
    def get(self, url: str) -> str: ...

    def post_json(self, url: str, payload: dict) -> dict: ...


class HttpSourceFetcher:
    def __init__(self, timeout: float = 60.0) -> None:
        self._timeout = timeout

    def get(self, url: str) -> str:
        request = urllib.request.Request(
            url, headers={"User-Agent": USER_AGENT}
        )
        with urllib.request.urlopen(request, timeout=self._timeout) as response:
            data = response.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise RuntimeError("source page is too large")
        return data.decode("utf-8", errors="replace")

    def post_json(self, url: str, payload: dict) -> dict:
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "User-Agent": USER_AGENT,
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=self._timeout) as response:
            return json.loads(response.read().decode("utf-8"))


def extract_notebook(text: str) -> str:
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return text
    cells = data.get("cells") if isinstance(data, dict) else None
    if not cells:
        return text
    parts = []
    for cell in cells:
        source = cell.get("source", [])
        if isinstance(source, list):
            source = "".join(source)
        if cell.get("cell_type") == "markdown":
            parts.append(COLAB_BADGE.sub("", source))
        elif cell.get("cell_type") == "code":
            parts.append("```\n" + source + "\n```")
    return "\n\n".join(parts)


def _rich_text(items) -> str:
    parts = []
    for item in items or []:
        if isinstance(item, list) and item:
            parts.append(str(item[0]))
    return "".join(parts)


def extract_notion(data: dict, page_id: str) -> str:
    blocks = (data.get("recordMap") or {}).get("block") or {}

    def value(block_id):
        entry = blocks.get(block_id)
        if not entry:
            return None
        raw = entry.get("value", {})
        return raw.get("value", raw)

    lines = []

    def render(block_id):
        block = value(block_id)
        if not block:
            return
        kind = block.get("type", "")
        properties = block.get("properties") or {}
        text = _rich_text(properties.get("title", []))
        if kind in ("header", "sub_header", "sub_sub_header"):
            level = {"header": "#", "sub_header": "##", "sub_sub_header": "###"}
            lines.append(f"{level[kind]} {text}")
        elif kind == "code":
            language = _rich_text(properties.get("language", []))
            lines.append(f"```{language}\n{text}\n```")
        elif kind in ("bulleted_list", "numbered_list", "to_do", "toggle"):
            lines.append(f"- {text}")
        elif kind == "quote":
            lines.append(f"> {text}")
        elif kind == "divider":
            lines.append("---")
        elif text:
            lines.append(text)
        for child in block.get("content", []) or []:
            render(child)

    page = value(page_id)
    if not page:
        return ""
    title = _rich_text((page.get("properties") or {}).get("title", []))
    if title:
        lines.append(f"# {title}")
    for child in page.get("content", []) or []:
        render(child)
    return "\n\n".join(line for line in lines if line.strip())


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "iframe"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "iframe"):
            self._skip = max(0, self._skip - 1)

    def handle_data(self, data):
        if self._skip == 0:
            self.parts.append(data)


def extract_html(text: str, base: str = "") -> str:
    parser = _TextExtractor()
    parser.feed(text)
    parser.close()
    joined = html.unescape(" ".join(parser.parts))
    return re.sub(r"\s+", " ", joined).strip()


def _hyphenate(page_id: str) -> str:
    raw = page_id.replace("-", "")
    if len(raw) != 32:
        return page_id
    return (
        f"{raw[0:8]}-{raw[8:12]}-{raw[12:16]}-{raw[16:20]}-{raw[20:32]}"
    )


class SourceResolver:
    def __init__(
        self,
        fetcher: SourceFetcher | None = None,
        html_base: str = "",
        max_chars: int = MAX_SOURCE_CHARS,
    ) -> None:
        self._fetcher = fetcher or HttpSourceFetcher()
        self._html_base = html_base
        self._max_chars = max_chars

    def resolve(
        self,
        lesson: Lesson,
        activities: Sequence[LessonActivity] = (),
    ) -> ResolvedSource | None:
        # Links win: a linked Notion page, HTML page, notebook, Colab, or gist
        # is treated as the authoritative source when it yields text.
        unpublished: ResolvedSource | None = None
        for source in lesson.sources:
            try:
                resolved = self._resolve_source(source)
            except Exception:
                resolved = None
            if resolved is None:
                continue
            if not resolved.published:
                unpublished = resolved
                continue
            if resolved.text.strip():
                return ResolvedSource(
                    resolved.kind,
                    resolved.text[: self._max_chars],
                    resolved.url,
                )

        # Fall back to the lesson's own Markdown when no link produced text.
        if lesson.content and lesson.content.strip():
            return ResolvedSource("reading", lesson.content[: self._max_chars])

        for activity in activities:
            if (
                activity.kind in ("assignment", "project")
                and activity.detail.strip()
            ):
                return ResolvedSource(
                    "activity", activity.detail[: self._max_chars]
                )

        return unpublished

    def _resolve_source(self, source) -> ResolvedSource | None:
        if source.kind == "colab":
            text = self._resolve_colab(source.url)
            if not text.strip():
                return None
            return ResolvedSource("colab", text, source.url)
        if source.kind == "gist":
            text = self._resolve_gist(source.url)
            if not text.strip():
                return None
            return ResolvedSource("gist", text, source.url)
        if source.kind == "notion":
            return self._resolve_notion(source.url)
        if source.kind == "html":
            return self._resolve_html(source.url)
        return None

    def _resolve_colab(self, url: str) -> str:
        path = urlparse(url).path
        if "/drive/" not in path:
            return ""
        drive_id = path.split("/drive/", 1)[1].split("/")[0]
        return extract_notebook(
            self._fetcher.get(
                "https://drive.google.com/uc?export=download&id=" + drive_id
            )
        )

    def _resolve_gist(self, url: str) -> str:
        parts = [part for part in urlparse(url).path.split("/") if part]
        if len(parts) < 2:
            return ""
        user = parts[0]
        gist_id = parts[1].removesuffix(".js")
        return extract_notebook(
            self._fetcher.get(
                f"https://gist.githubusercontent.com/{user}/{gist_id}/raw"
            )
        )

    def _resolve_notion(self, notion_id: str) -> ResolvedSource:
        page_id = _hyphenate(notion_id)
        url = f"https://www.notion.so/{page_id}"
        data = self._fetcher.post_json(
            "https://www.notion.so/api/v3/loadPageChunk",
            {
                "pageId": page_id,
                "limit": 100,
                "cursor": {"stack": []},
                "chunkNumber": 0,
                "verticalColumns": False,
            },
        )
        blocks = (data.get("recordMap") or {}).get("block") or {}
        if not blocks:
            return ResolvedSource("notion", "", url, published=False)
        return ResolvedSource("notion", extract_notion(data, page_id), url)

    def _resolve_html(self, source_url: str) -> ResolvedSource | None:
        if not self._html_base:
            return None
        if source_url.startswith(("http://", "https://")):
            url = source_url
        else:
            url = (
                self._html_base.rstrip("/")
                + "/"
                + source_url.lstrip("/")
            )
        return ResolvedSource(
            "html", extract_html(self._fetcher.get(url), url), url
        )
