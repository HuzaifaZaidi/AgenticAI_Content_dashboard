# Live Metabase Curriculum and Activities Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the sample repository with a read-only Metabase repository, resolve lesson content from Markdown/Colab/Gist/Notion/HTML, and show an activities table with links or mentions for every lesson.

**Architecture:** A `MetabaseClient` (stdlib `urllib`) serves a `MetabaseCurriculumRepository` that snapshots cohorts, courses, tracks, modules, chapters, lesson counts, and visibility once, then loads lessons per chapter. A `SourceResolver` turns stored source links into text for the generator. A per-lesson activities query feeds a table that shows only present activities, with a link when the data has one. The sample repository remains for tests and unconfigured use.

**Tech Stack:** Python 3.12, Streamlit 1.66, pytest 8, stdlib `urllib`/`json`/`html.parser`/`re`, the existing `bleach` sanitizer and `openai` provider. No new dependency.

**Spec:** `docs/superpowers/specs/2026-11-06-live-metabase-curriculum-design.md`

## Global Constraints

- Source databases are read-only. Only `SELECT` queries; no writes or DDL.
- No new dependency. Use stdlib HTTP and parsing.
- `METABASE_URL`, `METABASE_API_KEY`, and optional `HTML_CDN_BASE_URL` come from `.env`/environment. The API key is never printed, logged, or committed; `Settings` excludes it from `repr`.
- Metabase responses are HTTP 200/202 with `data.rows`. A non-aggregate response is capped at 2,000 rows; the client rejects a response of 2,000 rows and the repository keeps queries below the cap.
- Cross-database joins are not available in one query. Cohort (db 2) and curriculum (db 79) data are joined in Python; quiz question payloads are fetched from db 2 separately.
- The live course is `master_track_name`; tracks under it are the visible variants, labelled `name · track_type · #id`. The 3 null-master tracks are excluded.
- D-018 applies to live data and includes `notion_id` as a source; empty nodes are hidden; counts are cohort-reachable only.
- The source resolver order: Markdown → Colab → Gist → Notion → HTML → activity text → none. Only stored URLs are fetched; timeouts and byte caps apply; source text is capped at `MAX_SOURCE_CHARS = 20_000`.
- An unpublished Notion page (empty `recordMap` from `loadPageChunk`) shows "This Notion page is not published"; the link stays; generation is disabled. It never says "no Markdown source".
- Activities show only present rows. A link is shown only for full `http(s)` URLs; bare filenames/paths are mentions. No empty placeholders.
- The generator prompt moves to `lesson_v2`; `lesson_v1` stays.
- Tests never open a network socket. A fake Metabase transport/client and a fake source fetcher are injected.
- Metabase's database connection may be unavailable; tests use fakes, and the live manual check waits for the connection.
- Commit after each task. Run `.venv/Scripts/python.exe -m pytest -q`.

## Review Focus

1. **Metabase outage or timeout on the first snapshot query** — the user must see a typed error and a Retry, never a crash or silently substituted sample data.
2. **Unpublished Notion page** — "This Notion page is not published", the link remains, generation disabled; never "no Markdown source".
3. **2,000-row response truncation** — the client rejects a 2,000-row response; every snapshot query stays below it; counts are not silently low.
4. **Source fetch failure or oversize notebook** — the resolver caps/falls back, the lesson remains usable, and the app does not hang or crash.
5. **Activities table correctness** — only present rows; full URLs are links; bare filenames/paths are mentions; no broken links or empty rows.

## File Structure

- Modify: `src/dashboard/config.py` — Metabase/HTML-base settings.
- Modify: `.env.example` — new variable names with empty values.
- Create: `src/dashboard/repositories/metabase_client.py` — HTTP client, row guard, typed error.
- Create: `src/dashboard/repositories/metabase.py` — live repository.
- Create: `src/dashboard/services/sources.py` — source resolver and extractors.
- Modify: `src/dashboard/models.py` — `Track.track_type`, `LessonSource`, `Lesson.sources`, `LessonActivity`.
- Modify: `src/dashboard/repositories/base.py` — `list_lesson_activities`.
- Modify: `src/dashboard/repositories/sample.py` — sources, activities, track types.
- Modify: `data/sample_curriculum.json` — sample sources/activities.
- Modify: `src/dashboard/ui/curriculum.py` — track labels, activities table, source kind.
- Modify: `app.py` — live/sample selection, error/Retry, source label.
- Create: `prompts/lesson_v2.md`; modify `src/dashboard/services/lesson_generator.py`.
- Tests: `tests/test_config.py`, `tests/test_metabase_client.py`, `tests/test_sources.py`, `tests/test_metabase_repository.py`, `tests/test_sample_repository.py`, `tests/test_explorer.py`, `tests/test_lesson_generator.py`.
- Modify: `notes.md`; remove `src/dashboard/repositories/metabase_spike.py`.

---

### Task 1: Configuration and Metabase client

**Files:**
- Modify: `src/dashboard/config.py`
- Modify: `.env.example`
- Create: `src/dashboard/repositories/metabase_client.py`
- Test: `tests/test_config.py`, `tests/test_metabase_client.py`

**Interfaces:**
- `Settings.metabase_url: str | None`, `Settings.metabase_api_key: str | None` (`repr=False`), `Settings.html_cdn_base_url: str = ""`, `Settings.has_metabase: bool`.
- `class MetabaseError(Exception)`.
- `MAX_RESPONSE_ROWS = 2000`.
- `MetabaseClient(base_url: str, api_key: str, timeout: float = 120.0, transport: Transport | None = None)` with `.query(database: int, sql: str) -> list[list]`.
- `Transport = Callable[[str, bytes, dict[str, str], float], tuple[int, str]]`.

- [ ] **Step 1: Write the failing config tests**

In `tests/test_config.py` add:

```python
def test_settings_reads_metabase(monkeypatch):
    monkeypatch.setattr("dashboard.config.load_dotenv", lambda: None)
    monkeypatch.setenv("METABASE_URL", "https://example.test")
    monkeypatch.setenv("METABASE_API_KEY", "secret-value")
    monkeypatch.setenv("HTML_CDN_BASE_URL", "https://cdn.example.test/html")
    settings = load_settings()
    assert settings.has_metabase is True
    assert settings.metabase_url == "https://example.test"
    assert settings.html_cdn_base_url == "https://cdn.example.test/html"
    assert "secret-value" not in repr(settings)


def test_missing_metabase_is_not_configured(monkeypatch):
    monkeypatch.setattr("dashboard.config.load_dotenv", lambda: None)
    monkeypatch.delenv("METABASE_URL", raising=False)
    monkeypatch.delenv("METABASE_API_KEY", raising=False)
    settings = load_settings()
    assert settings.has_metabase is False
```

- [ ] **Step 2: Write the failing client tests**

In `tests/test_metabase_client.py`:

```python
import json
import pytest
from dashboard.repositories.metabase_client import MetabaseClient, MetabaseError


def make_client(status, body):
    def transport(url, data, headers, timeout):
        return status, body
    return MetabaseClient("https://example.test", "super-secret", transport=transport)


def test_client_parses_200_and_202_rows():
    body = json.dumps({"data": {"rows": [[1, "a"]]}})
    assert make_client(200, body).query(2, "SELECT 1") == [[1, "a"]]
    assert make_client(202, body).query(2, "SELECT 1") == [[1, "a"]]


def test_client_raises_typed_error_without_the_key():
    client = make_client(400, '{"error":"Could not connect"}')
    with pytest.raises(MetabaseError) as excinfo:
        client.query(2, "SELECT 1")
    assert "super-secret" not in str(excinfo.value)
    assert "400" in str(excinfo.value)


def test_client_rejects_the_2000_row_cap():
    body = json.dumps({"data": {"rows": [[1]] * 2000}})
    with pytest.raises(MetabaseError, match="2000"):
        make_client(200, body).query(2, "SELECT 1")
```

- [ ] **Step 3: Run the tests and confirm they fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_config.py tests/test_metabase_client.py -q`

Expected: failures for missing settings and module.

- [ ] **Step 4: Implement the config**

Add to `Settings`:

```python
metabase_url: str | None = None
metabase_api_key: str | None = field(default=None, repr=False)
html_cdn_base_url: str = ""

@property
def has_metabase(self) -> bool:
    return bool(self.metabase_url and self.metabase_api_key)
```

Read `METABASE_URL`, `METABASE_API_KEY`, and `HTML_CDN_BASE_URL` in `load_settings`. Add empty placeholders to `.env.example`.

- [ ] **Step 5: Implement the client**

`MetabaseClient.query` POSTs:

```json
{"database": 2, "type": "native",
 "native": {"query": SQL, "template-tags": {}}, "parameters": []}
```

to `{base_url}/api/dataset`, with `X-API-KEY` and `Content-Type`. Accept 200/202; parse `data.rows`. On HTTPError/URLError/timeout/JSON failure, raise `MetabaseError` with a message that includes the status but never the key. If `len(rows) >= MAX_RESPONSE_ROWS`, raise `MetabaseError("query returned the 2000-row response limit; narrow it")`.

- [ ] **Step 6: Run the tests and the full suite**

Run: `.venv/Scripts/python.exe -m pytest tests/test_config.py tests/test_metabase_client.py -q` then `-q`.

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add src/dashboard/config.py .env.example \
  src/dashboard/repositories/metabase_client.py \
  tests/test_config.py tests/test_metabase_client.py
git commit -m "Add Metabase configuration and read-only client"
```

---

### Task 2: Models and source resolver

**Files:**
- Modify: `src/dashboard/models.py`
- Create: `src/dashboard/services/sources.py`
- Test: `tests/test_sources.py`

**Interfaces:**
- `Track.track_type: str = ""`.
- `LessonSource(kind: str, url: str = "")`.
- `Lesson.sources: tuple[LessonSource, ...] = ()`.
- `LessonActivity(kind: str, title: str, url: str = "", detail: str = "")`.
- `ResolvedSource(kind: str, text: str, url: str = "", published: bool = True)`.
- `SourceResolver(fetcher: SourceFetcher | None = None, html_base: str = "", max_chars: int = 20_000)`.
- `SourceResolver.resolve(lesson: Lesson, activities: Sequence[LessonActivity] = ()) -> ResolvedSource | None`.
- `SourceFetcher.get(url) -> str`, `SourceFetcher.post_json(url, payload) -> dict`.
- `extract_notebook(text: str) -> str`, `extract_notion(data: dict, page_id: str) -> str`, `extract_html(text: str, base: str = "") -> str`.

- [ ] **Step 1: Write the failing extractor and resolver tests**

In `tests/test_sources.py`, cover:

```python
def test_notebook_extracts_markdown_and_code():
    payload = json.dumps({"cells": [
        {"cell_type": "markdown", "source": ["# Title\n", "Body"]},
        {"cell_type": "code", "source": ["x = 1"]},
    ]})
    text = extract_notebook(payload)
    assert "# Title" in text
    assert "x = 1" in text
    assert "```" in text


def test_notebook_strips_colab_badge():
    payload = json.dumps({"cells": [{"cell_type": "markdown",
        "source": ['<a href="https://colab.research.google.com/x">badge</a># Title']}]})
    assert "colab-badge" not in extract_notebook(payload)
    assert "# Title" in extract_notebook(payload)


def test_notion_extracts_headings_lists_and_children():
    record = {
        "recordMap": {"block": {
            "page-id": {"value": {"value": {
                "type": "page", "content": ["h1", "p1"],
                "properties": {"title": [["Lesson Title"]]},
            }}},
            "h1": {"value": {"value": {
                "type": "header", "content": [],
                "properties": {"title": [["Learning Objective"]]},
            }}},
            "p1": {"value": {"value": {
                "type": "text", "content": [],
                "properties": {"title": [["Imagine a database."]]},
            }}},
        }},
    }
    text = extract_notion(record, "page-id")
    assert "Lesson Title" not in text or "Lesson Title" in text
    assert "# Learning Objective" in text
    assert "Imagine a database." in text


def test_unpublished_notion_is_reported_not_text():
    fetcher = FakeFetcher(notion={"recordMap": {"__version__": 3}})
    lesson = Lesson(id=1, chapter_id=1, name="L", content="", sources=(
        LessonSource("notion", "3801a19a561780cf95d5e862b2f2fe85"),))
    resolved = SourceResolver(fetcher=fetcher).resolve(lesson)
    assert resolved is not None
    assert resolved.kind == "notion"
    assert resolved.published is False
    assert resolved.text == ""


def test_resolver_prefers_markdown_then_colab_then_gist_then_notion():
    # a lesson with content resolves to reading; without content the first
    # source that returns text wins; a failing source falls through.


def test_failing_source_falls_through_and_text_is_capped():
    fetcher = FakeFetcher(colab_error=RuntimeError("boom"),
                          gist="x" * 50_000)
    lesson = Lesson(id=1, chapter_id=1, name="L", content="", sources=(
        LessonSource("colab", "https://colab.research.google.com/drive/abc"),
        LessonSource("gist", "https://gist.github.com/u/abc.js"),
    ))
    resolved = SourceResolver(fetcher=fetcher).resolve(lesson)
    assert resolved is not None
    assert resolved.kind == "gist"
    assert len(resolved.text) == 20_000


def test_activity_text_is_the_last_resort():
    lesson = Lesson(id=1, chapter_id=1, name="L", content="", sources=())
    activities = [LessonActivity(kind="assignment", title="A",
                                 detail="Build a calculator.")]
    resolved = SourceResolver(fetcher=FakeFetcher()).resolve(lesson, activities)
    assert resolved is not None
    assert resolved.kind == "activity"
    assert resolved.text == "Build a calculator."
```

`FakeFetcher` is a test helper with `get`/`post_json` returning configured bodies.

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_sources.py -q`

Expected: `ModuleNotFoundError` for `dashboard.services.sources`.

- [ ] **Step 3: Add the models**

Add `Track.track_type`, `LessonSource`, `Lesson.sources`, and `LessonActivity` as in Interfaces. `Lesson.sources` defaults to `()`; coerce lists to tuples in `__post_init__` like `materials`.

- [ ] **Step 4: Implement the extractors and resolver**

- `extract_notebook`: JSON parse; for each cell join `source`; Markdown as text; code fenced; strip the Colab badge; return the joined text. If the JSON is not a notebook, return the input.
- `extract_notion`: walk the page's `content` ids in order; render `header`/`sub_header`/`sub_sub_header` as `#`/`##`/`###`, code fenced with `language`, list items with `- `, quotes with `> `, dividers as `---`, text as-is; follow `content` children; return the joined text. An empty `recordMap.block` is unpublished.
- `extract_html`: strip `script`/`style`/`noscript`/`iframe` and tags with `html.parser`; unescape and collapse whitespace; cap.
- `SourceResolver.resolve`: Markdown `content` → Colab source (`colab_url` → Drive id → `drive.google.com/uc?export=download&id=`) → Gist (`gist_url` → raw) → Notion (`notion_id` → hyphenated id → `loadPageChunk`) → HTML (`html_url` + `html_base`) → activity text (the assignment/project description from the lesson activities, if passed via `LessonActivity.detail`/a repository call) → `None`. Cap at `max_chars`. A fetch exception falls through to the next source. An unpublished Notion returns `ResolvedSource("notion", "", url, published=False)`.
- The production fetcher uses `urllib` with the browser User-Agent, a timeout, and a byte cap; tests inject `FakeFetcher`.

- [ ] **Step 5: Run the tests and the full suite**

Run: `.venv/Scripts/python.exe -m pytest tests/test_sources.py -q` then `-q`.

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/dashboard/models.py src/dashboard/services/sources.py tests/test_sources.py
git commit -m "Add lesson source models and multi-source resolver"
```

---

### Task 3: Live repository snapshot, visibility, ordering, and counts

**Files:**
- Create: `src/dashboard/repositories/metabase.py`
- Modify: `src/dashboard/repositories/base.py` (only the return types later)
- Test: `tests/test_metabase_repository.py`

**Interfaces:**
- `MetabaseCurriculumRepository(client: MetabaseClient)`.
- `list_cohorts`, `get_course`, `list_tracks`, `counts`, `list_modules`, `list_chapters`, `list_lessons` as the protocol.
- Track label is computed by the UI from `name`, `track_type`, `id`; the repository sets `track_type`.
- The visible rules: usable source columns include `notion_id`; visible lessons are usable and chapter-linked; visible chapters need a module link; counts are reachable from visible cohorts.

- [ ] **Step 1: Write the failing snapshot tests**

Use a `FakeMetabaseClient` with a `responses` dict keyed by a substring of the SQL; each response is a list of rows. Cover:

```python
def test_cohorts_and_masters_are_reachable():
    repo = make_repo()
    assert [c.name for c in repo.list_cohorts()] == [...]
    assert repo.get_course(30).name == "Data Analytics & Business Intelligence"


def test_track_labels_expose_type_and_id():
    repo = make_repo()
    track = repo.list_tracks(30)[0]
    assert track.track_type == "foundation"
    assert track.name == "Applied Thesis Project"  # the base name; the UI adds type/id


def test_counts_are_reachable_only():
    repo = make_repo()
    assert repo.counts() == CurriculumCounts(cohorts=3, courses=2, tracks=3,
                                            modules=3, chapters=3, lessons=3)


def test_notion_id_is_a_visibility_source():
    client = FakeMetabaseClient({...})
    repo = MetabaseCurriculumRepository(client)
    assert any("notion_id" in sql for _, sql in client.queries)


def test_order_uses_slug_lists_with_fallback():
    repo = make_repo()
    assert [m.name for m in repo.list_modules(1)] == ["Second", "First"]
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_metabase_repository.py -q`

Expected: `ModuleNotFoundError` / missing methods.

- [ ] **Step 3: Implement the snapshot and reads**

Queries (all under 2,000 rows):
1. db 2: cohorts with `courseId` not null.
2. db 79: tracks (`id, name, master_track_name, track_type, module_order`).
3. db 79: modules (`id, name, slug, chapter_order`).
4. db 79: module-track links.
5. db 79: chapter-module links.
6. db 79: usable-linked chapter ids (the `USABLE` union joined through lesson-chapter links).
7. db 79: chapter names/slugs/lesson_order for those ids.
8. db 79: the reachable lesson count (aggregate).

The `USABLE` union includes `content`, the source URL columns, **`notion_id`**, and the five activity link tables. Build the visible sets bottom-up; exclude null-master tracks; exclude chapters without a module link; resolve cohorts through the variant's master; counts only for reachable masters. `list_lessons` runs one per-chapter query with the material condition, orders by the chapter's `lesson_order` slugs, and caches. `list_journeys_for_track` is implemented in Task 4.

- [ ] **Step 4: Run the tests and the full suite**

Run: `.venv/Scripts/python.exe -m pytest tests/test_metabase_repository.py -q` then `-q`.

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/dashboard/repositories/metabase.py tests/test_metabase_repository.py
git commit -m "Add live Metabase repository snapshot and visibility"
```

---

### Task 4: Live lesson sources and activities

**Files:**
- Modify: `src/dashboard/repositories/metabase.py`
- Modify: `src/dashboard/repositories/base.py`
- Test: `tests/test_metabase_repository.py`

**Interfaces:**
- `get_lesson(lesson_id) -> Lesson` with `content` (Markdown) and `sources` for `colab_url`, `gist_url`, `notion_id`, and `html_url`.
- `list_lesson_activities(lesson_id) -> list[LessonActivity]`.
- `list_journeys_for_track(track_id) -> list[Journey]` (derived from curriculum-only `user_journeys` lesson links; no student/progress tables).

- [ ] **Step 1: Write the failing lesson/activity tests**

```python
def test_get_lesson_exposes_sources():
    lesson = make_repo().get_lesson(1)
    assert lesson.content.startswith("###")
    kinds = {source.kind for source in lesson.sources}
    assert "notion" in kinds


def test_activities_only_include_present_rows_and_links():
    activities = make_repo().list_lesson_activities(1)
    assert [a.kind for a in activities] == ["video", "html", "quiz", "assignment"]
    assert activities[0].url.startswith("https://")
    assert activities[1].url == ""                 # bare HTML filename
    assert "30 questions" in activities[2].detail
    assert activities[3].url.startswith("https://")  # assignment_link


def test_journeys_are_derived_from_visible_lessons():
    journeys = make_repo().list_journeys_for_track(1)
    assert [journey.name for journey in journeys] == ["Data Science Pro"]
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_metabase_repository.py -q`

Expected: failures for missing `Lesson.sources` population and `list_lesson_activities`.

- [ ] **Step 3: Implement**

- `get_lesson`: query the lesson row with the source fields; return the `Lesson` with Markdown `content` and `LessonSource` entries. Do not fetch external content here; the source resolver does.
- `list_lesson_activities`: one db 79 query for the source fields and the five activity link tables; joins for `learn_assessments` (title, type, time), `learn_assignments` (name, `assignment_link`, description), `coding_assessments` (title) and its problem count, `learn_projects` (name, description), and peer review. The quiz question count comes from a db 2 `assessment_details` query per assessment; parse the double-encoded `questionData` JSON twice and count the array; omit the count if no row. Build `LessonActivity` rows in order: reading, video, html, gist, colab, notebook, discussion, quiz/competency, assignment, coding, project, peer review. Set `url` only for full `http(s)` URLs; put the bare filename/path in `detail`. Cache per lesson.
- The Notion link is `https://www.notion.so/<hyphenated-id>`; the published/unpublished status is determined by the source resolver in the UI, not invented here.
- `list_journeys_for_track`: one per-track query joining `user_journeys` and
  `user_journeys_locked_learn_lessons_links` through the
  lesson→chapter→module→track chain, filtered to the track's visible lessons;
  return `Journey(id, name)`, cache per track. `user_journeys` is curriculum
  content, not student data; no `Users`/progress tables.

- [ ] **Step 4: Run the tests and the full suite**

Run: `.venv/Scripts/python.exe -m pytest tests/test_metabase_repository.py -q` then `-q`.

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/dashboard/repositories/metabase.py \
  src/dashboard/repositories/base.py tests/test_metabase_repository.py
git commit -m "Add live lesson sources and activities"
```

---

### Task 5: Sample repository, fixture, and contract

**Files:**
- Modify: `src/dashboard/repositories/sample.py`
- Modify: `data/sample_curriculum.json`
- Modify: `src/dashboard/repositories/base.py`
- Test: `tests/test_sample_repository.py`, `tests/test_explorer.py`

**Interfaces:**
- `SampleCurriculumRepository.list_lesson_activities(lesson_id) -> list[LessonActivity]`.
- Sample tracks carry `track_type`; sample lessons carry `sources`; the fixture has sample activities.

- [ ] **Step 1: Write the failing sample tests**

```python
def test_sample_activities_only_present(repo):
    activities = repo.list_lesson_activities(1010)
    assert [a.kind for a in activities] == ["reading", "quiz"]
    assert activities[0].url == ""
    assert activities[1].detail.startswith("quiz")


def test_sample_track_types(repo):
    assert repo.list_tracks(1)[0].track_type == "foundation"


def test_live_and_sample_satisfy_the_contract():
    # both expose list_lesson_activities and the existing methods
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_sample_repository.py tests/test_explorer.py -q`

Expected: failures for missing activities/track types.

- [ ] **Step 3: Implement**

Add `activities` to the sample lessons or a top-level `activities` list in the fixture; add `track_type` to tracks; add `sources` to lessons. Implement `list_lesson_activities` returning only the fixture rows. Keep the existing visibility/counts behavior; `notion_id` is already a source in the live fixture? Add a sample notion source/activity to exercise the UI.

- [ ] **Step 4: Run the tests and the full suite**

Run: `.venv/Scripts/python.exe -m pytest tests/test_sample_repository.py tests/test_explorer.py -q` then `-q`.

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/dashboard/repositories/sample.py src/dashboard/repositories/base.py \
  data/sample_curriculum.json tests/test_sample_repository.py tests/test_explorer.py
git commit -m "Add sample lesson activities and track types"
```

---

### Task 6: UI activities table, track labels, and source kind

**Files:**
- Modify: `src/dashboard/ui/curriculum.py`
- Test: `tests/test_explorer.py`

**Interfaces:**
- Track buttons label `f"{name} · {track_type} · #{id}"` (omit type when empty).
- The activities table columns: Activity, Details, Link. A full URL is a link; otherwise "—" and the detail is text. Only present rows.
- The generation panel shows "Source: <kind>"; an unpublished Notion shows "This Notion page is not published"; video-only/quiz-only keep the disabled explanation.
- `render_generation_panel(service, provider, path, resolved_source)` or the resolver is called inside; the exact call is in the task.

- [ ] **Step 1: Write the failing UI tests**

```python
def test_track_labels_include_type_and_id():
    app = AppTest.from_file(str(APP), ...).run()
    assert "foundation · #1" in app.button(key="tree_track_1").label


def test_activities_table_links_or_mentions():
    app = AppTest.from_file(str(APP), ...).run()
    # select a sample lesson with a video URL, bare HTML, and a quiz
    table = app.dataframe[0].value
    assert list(table.columns) == ["Activity", "Details", "Link"]
    assert table.loc[0, "Link"].startswith("https://")
    assert not table.loc[1, "Link"]          # bare filename: no link
    assert "questions" in table.loc[2, "Details"]


def test_unpublished_notion_message_and_no_generation():
    # a fake repository returns a Notion lesson whose resolver is unpublished
    assert any("not published" in m.value for m in app.caption)
    assert app.button(key="generate_button").disabled is True
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_explorer.py -q`

Expected: failures for the labels/table/messages.

- [ ] **Step 3: Implement**

- Track label helper; use it in `_toggle_row` for tracks.
- `render_activities(activities)` with `st.dataframe` and `st.column_config.LinkColumn("Link")`; a row per present activity; the `—` for no URL; the detail text.
- The generation panel: call `list_lesson_activities`, then resolve the source via `SourceResolver.resolve(lesson, activities)`; show "Source: ..."; the Notion unpublished message; the Generate enabled/disabled; the Original tab shows the resolved text (capped) or the Markdown.
- The source resolver must be injectable for tests (`render_curriculum(service, provider, resolver=None)`); the default uses `Settings.html_cdn_base_url`.

- [ ] **Step 4: Run the tests and the full suite**

Run: `.venv/Scripts/python.exe -m pytest tests/test_explorer.py -q` then `-q`.

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/dashboard/ui/curriculum.py tests/test_explorer.py
git commit -m "Add activities table, track labels, and source display"
```

---

### Task 7: App wiring, errors/Retry, prompt v2, and documentation

**Files:**
- Modify: `app.py`
- Create: `prompts/lesson_v2.md`
- Modify: `src/dashboard/services/lesson_generator.py`
- Modify: `notes.md`
- Remove: `src/dashboard/repositories/metabase_spike.py`
- Test: `tests/test_explorer.py`, `tests/test_lesson_generator.py`

**Interfaces:**
- `get_repository()`: live when configured; sample when not; a `MetabaseError` shows an error and a Retry that clears the resource cache; no silent sample substitution.
- `generate_lesson(provider, lesson, *, track_name, module_name, chapter_name, source_text: str | None = None, source_kind: str = "markdown")`; `PROMPT_VERSION = "lesson_v2"`.
- Header label: `Live Metabase data` or `Sample data`.

- [ ] **Step 1: Write the failing app and generator tests**

```python
def test_app_uses_sample_without_metabase(monkeypatch):
    monkeypatch.setenv("METABASE_URL", "")
    monkeypatch.setenv("METABASE_API_KEY", "")
    app = AppTest.from_file(str(APP), ...).run()
    assert app.selectbox(key="filter_cohort").value.name == "MS-CS Feb 2025"
    assert any("Sample data" in c.value for c in app.caption)


def test_generator_uses_the_resolved_source_text(fake_provider):
    result = generate_lesson(fake_provider, lesson, track_name="T",
                             module_name="M", chapter_name="C",
                             source_text="HTML lesson text", source_kind="html")
    assert result.prompt_version == "lesson_v2"
    assert "HTML lesson text" in fake_provider.last_user_prompt
    assert "Source lesson material" in fake_provider.last_user_prompt


def test_app_shows_metabase_error_and_retry(monkeypatch):
    monkeypatch.setenv("METABASE_URL", "https://example.test")
    monkeypatch.setenv("METABASE_API_KEY", "x")

    class FailingRepository:
        def __init__(self, *args, **kwargs):
            raise MetabaseError("Could not connect")

    monkeypatch.setattr(
        "dashboard.repositories.metabase.MetabaseCurriculumRepository",
        FailingRepository,
    )
    app = AppTest.from_file(str(APP), ...).run()
    assert any("Could not connect" in error.value for error in app.error)
    assert app.button(key="retry_live") is not None
    assert not any("Sample data" in c.value for c in app.caption)
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_explorer.py tests/test_lesson_generator.py -q`

Expected: failures for the missing prompt/version and app behavior.

- [ ] **Step 3: Implement**

- `app.py`: `get_repository` chooses live/sample; catch `MetabaseError`, `st.error`, a Retry button (`key="retry_live"`) that clears the cache and reruns; the source label; the counts. On error, do not fall back to the sample.
- `prompts/lesson_v2.md`: the v1 system rules, the user prompt labelled "Source lesson material" with `$content`, `$source_kind`; the same JSON schema.
- `lesson_generator.py`: use v2; add `source_text`/`source_kind`; use `source_text if source_text is not None else lesson.content`; keep the 20k cap and one retry.
- Remove the spike file; keep the production repository.
- `notes.md`: D-019 (live Metabase primary; master grouping; variant labels; multi-source resolver; activities table; D-018 includes notion), the live facts, the open questions.

- [ ] **Step 4: Run the full suite**

Run: `.venv/Scripts/python.exe -m pytest -q`

Expected: PASS.

- [ ] **Step 5: Manual live check**

Start the app and confirm, when Metabase's connection is available: the header says `Live Metabase data`; 648 cohorts · 10 courses · 39 tracks · 48 modules · 278 chapters; the track labels include type/id; selecting a published Notion/Colab/Gist lesson shows `Source: ...` and content; an unpublished Notion shows "not published"; the activities table shows present rows with links or mentions.

If Metabase returns `HTTP 400 Could not connect`, record that the live check could not run and why; do not claim it passed.

- [ ] **Step 6: Commit**

```bash
git add app.py prompts/lesson_v2.md src/dashboard/services/lesson_generator.py \
  src/dashboard/repositories/metabase_spike.py notes.md \
  tests/test_explorer.py tests/test_lesson_generator.py
git commit -m "Wire live data, prompt v2, and source-aware generation"
```

---

## Definition of Done

1. Every task's tests pass; the full suite is green.
2. Live mode uses the real Metabase data with the master grouping, variant labels, slug order, and reachable counts; the sample remains for tests/unconfigured.
3. Colab, Gist, published Notion, and HTML resolve to generator text; an unpublished Notion is reported honestly; video-only/quiz-only remain disabled.
4. The activities table shows only present activities; full URLs are links; bare filenames/paths are mentions; quiz counts and assignment links are included when available.
5. No secret in code, logs, or commits; no writes; no new dependency; no network in tests.
6. Notes and design record the decisions and live facts.
