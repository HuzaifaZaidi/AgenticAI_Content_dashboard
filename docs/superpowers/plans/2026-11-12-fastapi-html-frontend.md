# FastAPI + HTML/CSS/JS Frontend Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the Streamlit presentation layer with a public FastAPI backend and a plain HTML/CSS/JS frontend that reproduces every current behaviour, without modifying the Streamlit app.

**Architecture:** One FastAPI process (uvicorn, one worker) serves `/api/*` and the static `web/` files. Existing repositories, services, AI workflows, storage, prompts, and exports are imported unchanged. Sessions are server-side in memory keyed by a tab-scoped token in a JavaScript variable. Generation runs in a bounded thread pool; the browser polls a job endpoint.

**Tech Stack:** Python 3.12, FastAPI, Uvicorn, Pydantic 2, plain HTML/CSS/ES modules, pytest, Render free Docker service.

**Spec:** `docs/superpowers/specs/2026-11-12-fastapi-html-frontend-design.md`

## Global Constraints

- Python 3.12; new runtime packages only FastAPI and Uvicorn, declared in `requirements-api.txt`.
- **Never modify:** `app.py`, `src/dashboard/ui/**`, `requirements.txt`, `pyproject.toml`, `runtime.txt`, `.devcontainer/**`, `DEPLOYMENT.md`, or any Streamlit Cloud setting.
- New code lives only in `src/dashboard/api/`, `web/`, `tests/api/`, plus `Dockerfile`, `requirements-api.txt`, `render.yaml`, `DEPLOYMENT-FASTAPI.md`.
- Source databases are read-only. Never add a write query.
- Never send the Metabase key, a DeepSeek key, or lesson source text to the browser except the final generated artifact.
- Session token: `POST /api/session` returns a 32-byte URL-safe token; the browser holds it only in a JavaScript variable and sends `X-Session-Token`. No cookies, `sessionStorage`, or `localStorage`.
- One uvicorn worker. Thread pool size 2. Queue cap 10. Job TTL 1 hour. Session idle TTL 2 hours. Generation limit 10 per session per hour. Request limit 240 per IP per minute.
- Public app, no authentication. Render free service may sleep; sessions and SQLite history are ephemeral.
- All user-visible copy must match the Streamlit app exactly; the spec §7 is authoritative.
- Tests run with `.venv/Scripts/python.exe -m pytest -q`. The existing Streamlit tests must keep passing.
- Browser verification is a written manual checklist; Playwright is not added.

## Review Focus

1. **Session token missing, expired, or lost to a host sleep** — the UI must recover by creating a new session and showing Settings as unconfigured, never loop on 401 or crash.
2. **Lesson with no usable source or an unpublished Notion page** — the job must end with the exact message, cost nothing at the model, and never hang in `loading_source`.
3. **Duplicate course, track, or cohort names** — disambiguating suffixes must appear at every level; two different nodes must never render with the same label.
4. **Cross-session access to a job or download** — a token from another tab must receive 404, never another user's generated content.
5. **Metabase unavailable at startup** — the app must fall back to sample data and show the error banner, never fail to boot or silently present sample data as live.

---

### Task 1: API skeleton, dependencies, health, static shell

**Files:**
- Create: `requirements-api.txt`
- Create: `src/dashboard/api/__init__.py`
- Create: `src/dashboard/api/main.py`
- Create: `web/index.html` (minimal shell with `#app`), `web/assets/styles.css` (empty), `web/assets/app.js` (empty module)
- Test: `tests/api/__init__.py`, `tests/api/conftest.py`, `tests/api/test_health.py`

**Interfaces:**
- Produces: `create_app(settings: Settings | None = None, *, repository_factory=None, store=None, provider_factory=None, resolver_factory=None) -> FastAPI`; module-level `app = create_app()`; `GET /api/health -> {"status": "ok"}`; `GET / -> web/index.html`; `GET /assets/*` static files; every response carries `Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; frame-src 'self'; object-src 'none'; base-uri 'none'`.

- [ ] **Step 1: Create `requirements-api.txt`**

```text
fastapi>=0.115
uvicorn[standard]>=0.32
```

- [ ] **Step 2: Install the approved packages**

Run: `.venv/Scripts/python.exe -m pip install -r requirements-api.txt`
Expected: both packages install; `requirements.txt` is unchanged.

- [ ] **Step 3: Write the failing test**

```python
# tests/api/conftest.py
import pytest
from dashboard.config import Settings

@pytest.fixture
def settings(tmp_path):
    # No Metabase credentials: the app uses the synthetic sample repository.
    return Settings(sqlite_path=str(tmp_path / "app.sqlite3"))

# tests/api/test_health.py
from fastapi.testclient import TestClient
from dashboard.api.main import create_app

def test_health_returns_ok(settings):
    client = TestClient(create_app(settings=settings))
    assert client.get("/api/health").json() == {"status": "ok"}

def test_index_is_served(settings):
    client = TestClient(create_app(settings=settings))
    response = client.get("/")
    assert response.status_code == 200
    assert '<div id="app"' in response.text

def test_security_headers_are_present(settings):
    response = TestClient(create_app(settings=settings)).get("/")
    assert "default-src 'self'" in response.headers["content-security-policy"]
```

- [ ] **Step 4: Run it and confirm failure**

Run: `.venv/Scripts/python.exe -m pytest tests/api/test_health.py -q`
Expected: FAIL with `ModuleNotFoundError: dashboard.api`.

- [ ] **Step 5: Implement `create_app`**

In `main.py`, build the FastAPI app, add `GET /api/health`, mount `web/assets` with `StaticFiles`, and return `FileResponse` for `/`. Add HTTP middleware setting the CSP header from the Interfaces block. Resolve `web/` and `data/sample_curriculum.json` from `Path(__file__).resolve().parents[3]`. `web/index.html` must contain `<div id="app"></div>`. `create_app` must not call `load_settings()` when `settings` is supplied, so tests never read `.env` or Metabase credentials.

- [ ] **Step 6: Run the tests**

Run: `.venv/Scripts/python.exe -m pytest tests/api/test_health.py -q`
Expected: 2 passed.

- [ ] **Step 7: Commit**

```bash
git add requirements-api.txt src/dashboard/api web tests/api
git commit -m "feat(api): scaffold FastAPI app with health and static shell"
```

---

### Task 2: Error envelope, session store, `POST /api/session`

**Files:**
- Create: `src/dashboard/api/errors.py`, `src/dashboard/api/sessions.py`
- Modify: `src/dashboard/api/main.py`
- Test: `tests/api/test_sessions.py`

**Interfaces:**
- Produces: `AppError(status: int, code: str, message: str)`; handler returning `{"error": {"code", "message"}}`; `SessionState` with `token`, `api_key: str | None`, `model: str | None`, `resolved_sources: dict[int, tuple[Lesson, ResolvedSource]]`, `activities: dict[int, list[LessonActivity]]`, `jobs: dict[str, "Job"]` (forward reference; `Job` arrives in Task 7), `active_job_id: str | None`, `recent_generations: deque[float]`, `lock: RLock`, `last_seen: float`; `SessionStore.create() -> str`, `get(token) -> SessionState | None`, `evict_idle(now) -> None`; dependency `require_session(request) -> SessionState` (401 `no_session`); `RateLimiter(limit=240, window_seconds=60)` applied to `/api/*` by client IP, excluding `/api/health`.
- Consumes: nothing from earlier tasks except `create_app`.

- [ ] **Step 1: Write the failing tests**

```python
def test_create_session_returns_32_byte_token():
    client = TestClient(create_app())
    token = client.post("/api/session").json()["token"]
    assert len(urlsafe_b64decode(token + "==")) == 32

def test_missing_and_unknown_tokens_are_401():
    client = TestClient(create_app())
    assert client.get("/api/session/config").status_code == 401
    assert client.get("/api/session/config", headers={"X-Session-Token": "nope"}).status_code == 401

def test_two_sessions_are_independent():
    client = TestClient(create_app())
    a = client.post("/api/session").json()["token"]
    b = client.post("/api/session").json()["token"]
    assert a != b
```

(Add a lightweight `GET /api/session/config` in this task that returns `{configured: false, model: <default>, base_url: <default>}` so the session dependency is exercised; Task 6 completes its mutations.)

- [ ] **Step 2: Run and confirm failure**

Run: `.venv/Scripts/python.exe -m pytest tests/api/test_sessions.py -q`
Expected: FAIL (`404` for `/api/session`).

- [ ] **Step 3: Implement sessions and errors**

Use `secrets.token_urlsafe(32)`, `time.monotonic()`, and one `threading.RLock`. `evict_idle` removes sessions older than 7200 seconds. The error handler must never include a traceback. The rate limiter keeps a per-IP deque of timestamps in memory and returns 429 `rate_limited` with message `Too many requests. Try again shortly.` Add a test that 241 requests from one client in a fresh app return 429 on the last one.

- [ ] **Step 4: Run the tests**

Run: `.venv/Scripts/python.exe -m pytest tests/api/test_sessions.py -q`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add src/dashboard/api tests/api/test_sessions.py
git commit -m "feat(api): add error envelope and tab-scoped sessions"
```

---

### Task 3: Label formatting parity

**Files:**
- Create: `src/dashboard/api/labels.py`
- Test: `tests/api/test_labels.py`

**Interfaces:**
- Produces: `UNASSIGNED_COURSE_ID = 0`, `UNASSIGNED_COURSE_NAME = "Cohorts without a verified curriculum"`, `COHORT_PLACEHOLDER = "— choose a cohort —"`, `course_labels(courses: list[Course]) -> dict[int, str]`, `track_labels(tracks: list[Track]) -> dict[int, str]`, `find_labels(pairs: list[tuple[Course, Cohort]]) -> dict[tuple[int, str], str]`.

- [ ] **Step 1: Write the failing tests**

Cover, with the same expected strings as the Streamlit UI tests: unique course name unchanged; duplicate course name gets ` · #<id>`; unique track unchanged; duplicate track gets ` · <type> · #<id>`; cohort label `name — course`, duplicate course adds ` · course #id`, duplicate cohort adds ` (#first8)`; unassigned cohort name falls back to `Cohort {id[:8]}`.

- [ ] **Step 2: Run and confirm failure**

Run: `.venv/Scripts/python.exe -m pytest tests/api/test_labels.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implement the four functions**

Copy the formatting rules from `src/dashboard/ui/curriculum.py:88-130`; do not import that module.

- [ ] **Step 4: Run the tests**

Run: `.venv/Scripts/python.exe -m pytest tests/api/test_labels.py -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add src/dashboard/api/labels.py tests/api/test_labels.py
git commit -m "feat(api): add curriculum label formatting"
```

---

### Task 4: App context, catalog, and reload

**Files:**
- Create: `src/dashboard/api/context.py`
- Modify: `src/dashboard/api/main.py`, `src/dashboard/api/schemas.py`, `src/dashboard/api/routes.py`
- Test: `tests/api/test_catalog.py`, `tests/api/fakes.py`

**Interfaces:**
- Produces: `AppContext` dataclass with `settings`, `store`, `sessions`, `repository_choice`, `repository_factory`, `provider_factory`, `resolver_factory`, `lock`, `service() -> ExplorerService`, `reload() -> None`; `GET /api/catalog -> CatalogResponse`; `POST /api/reload -> {"ok": true}`.
- Consumes: `build_repository`, `GenerationStore`, `ExplorerService`, label functions.

`CatalogResponse` fields: `source`, `error`, `counts` (`cohorts/courses/tracks/modules/chapters/lessons`), `courses: list[{id, name, label}]`, `unassigned_course: {id, name, label} | None`, `cohorts: list[{id, name, course_id, label, course_type, start_date}]`, `data_source_label` (`"Live Metabase"` or `"Synthetic sample"`).

- [ ] **Step 1: Write the failing tests**

```python
def test_catalog_exposes_source_counts_and_pairs(catalog_client):
    body = catalog_client.get("/api/catalog", headers=TOKEN).json()
    assert body["source"] == "sample"
    assert body["counts"]["lessons"] == 1
    assert body["courses"][0]["label"] == "Course"
    assert any(pair["course_id"] == 0 for pair in body["cohorts"])

def test_reload_rebuilds_the_repository(catalog_client, repo_factory):
    catalog_client.post("/api/reload", headers=TOKEN)
    assert repo_factory.calls == 2

def test_catalog_reports_sample_fallback_error(fallback_client):
    body = fallback_client.get("/api/catalog", headers=TOKEN).json()
    assert body["source"] == "sample"
    assert body["error"] == "ConnectionError: metabase down"
```

`tests/api/fakes.py` provides `FakeRepository` implementing the full protocol and `make_client(...)` with a token header.

- [ ] **Step 2: Run and confirm failure**

Run: `.venv/Scripts/python.exe -m pytest tests/api/test_catalog.py -q`
Expected: FAIL (`404`).

- [ ] **Step 3: Implement context, catalog, and reload**

`create_app` accepts `repository_factory` for tests; default builds `build_repository(settings, sample_path)`. Catalog calls `list_courses`, `list_cohorts` per course, and `list_unassigned_cohorts`; unassigned pairs use course id 0. Reload replaces `repository_choice` under the context lock.

- [ ] **Step 4: Run the tests**

Run: `.venv/Scripts/python.exe -m pytest tests/api/test_catalog.py -q`
Expected: 2 passed.

- [ ] **Step 5: Commit**

```bash
git add src/dashboard/api tests/api
git commit -m "feat(api): add catalog and repository reload"
```

---

### Task 5: Lazy tree endpoints and lesson detail

**Files:**
- Modify: `src/dashboard/api/routes.py`, `src/dashboard/api/schemas.py`
- Test: `tests/api/test_tree.py`

**Interfaces:**
- Produces: `GET /api/courses/{course_id}/tracks` → `{"tracks": [{id, name, track_type, label}]}`; `GET /api/tracks/{track_id}/modules` → `{"modules": [{id, name}]}`; `GET /api/modules/{module_id}/chapters`; `GET /api/chapters/{chapter_id}/lessons` → lessons with `label = f"{name} · #{id}"`; `GET /api/tracks/{track_id}/journeys` → `{"journeys": [{id, name}]}`; `GET /api/lessons/{lesson_id}` → `{id, name, activities: [{title, kind, url}], activity_error}`.

- [ ] **Step 1: Write the failing tests**

```python
def test_tree_endpoints_are_lazy_and_labelled(catalog_client):
    tracks = catalog_client.get("/api/courses/1/tracks", headers=TOKEN).json()
    assert tracks["tracks"][0]["label"] == "Track"
    lessons = catalog_client.get("/api/chapters/1/lessons", headers=TOKEN).json()
    assert lessons["lessons"][0]["label"] == "Lesson · #1"

def test_lesson_detail_never_returns_content(catalog_client):
    body = catalog_client.get("/api/lessons/1", headers=TOKEN).json()
    assert "content" not in body
    assert body["activities"] == []

def test_unknown_entity_is_404(catalog_client):
    assert catalog_client.get("/api/courses/999/tracks", headers=TOKEN).status_code == 404
```

- [ ] **Step 2: Run and confirm failure**

Run: `.venv/Scripts/python.exe -m pytest tests/api/test_tree.py -q`
Expected: FAIL (`404` for the known ids).

- [ ] **Step 3: Implement the endpoints**

Use `ExplorerService`; convert `NotFoundError` to `AppError(404, "not_found", ...)`. Activity mapping: `title or kind`, `kind`, `url or ""`. Catch activity exceptions into `activity_error` with the text `Could not load activities: {exc}`.

- [ ] **Step 4: Run the tests**

Run: `.venv/Scripts/python.exe -m pytest tests/api/test_tree.py -q`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add src/dashboard/api tests/api/test_tree.py
git commit -m "feat(api): add lazy curriculum tree and lesson detail"
```

---

### Task 6: Settings endpoints

**Files:**
- Modify: `src/dashboard/api/routes.py`, `src/dashboard/api/schemas.py`, `src/dashboard/api/sessions.py`
- Test: `tests/api/test_settings_api.py`

**Interfaces:**
- Produces: `GET /api/session/config -> {configured, model, base_url}`; `PUT /api/session/config` body `{model, api_key = "", clear_key = false}` → same shape. `SessionState.model` defaults to `settings.deepseek_model`; `SessionState.api_key` starts `None`.

- [ ] **Step 1: Write the failing tests**

Mirror `tests/test_settings_ui.py`: starts unconfigured with the default model; save stores key and model; blank key keeps; clear removes; clear + new key is 422 `either a new key or removal`; whitespace in key is 422; model `bad model` is 422.

```python
def test_save_stores_key_and_model(client):
    response = client.put("/api/session/config", headers=TOKEN,
                          json={"model": "deepseek-chat", "api_key": "sk-test"})
    body = response.json()
    assert body["configured"] is True and body["model"] == "deepseek-chat"
    assert "sk-test" not in response.text
```

- [ ] **Step 2: Run and confirm failure**

Run: `.venv/Scripts/python.exe -m pytest tests/api/test_settings_api.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement validation and mutation**

Model regex `[A-Za-z0-9._:/@-]+` full match; reject empty model; reject any whitespace in a supplied key; reject `clear_key` with a non-empty key. Success message is rendered client-side; the API returns only the config. Messages: `Model must be a non-empty name without spaces or line breaks.`, `Choose either a new key or removal, not both.`, `API key must not contain spaces or line breaks.`

- [ ] **Step 4: Run the tests**

Run: `.venv/Scripts/python.exe -m pytest tests/api/test_settings_api.py -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add src/dashboard/api tests/api/test_settings_api.py
git commit -m "feat(api): add per-session settings endpoints"
```

---

### Task 7: Job runner core and generation validation

**Files:**
- Create: `src/dashboard/api/jobs.py`
- Modify: `src/dashboard/api/routes.py`, `src/dashboard/api/schemas.py`, `src/dashboard/api/context.py`
- Test: `tests/api/test_jobs.py`

**Interfaces:**
- Produces: `Job` and `KindState` dataclasses; `JobRunner(max_workers=2, max_queue=10)` with `submit(job, work) -> bool`; `POST /api/session/generations` → 202 `{"job_id"}`, `GET /api/jobs/{job_id} -> JobOut`. `JobOut`: `{id, stage, lesson_id, lesson_name, lesson, quiz, error}`; `KindState`: `{requested, status, error, model, prompt_version, tokens_in, tokens_out, full_html, quiz_doc, source_kind, history_warning}`. Stages: `loading_source`, `generating_lesson`, `generating_quiz`, `done`.
- Consumes: session store, `ExplorerService.get_lesson`, job runner.

- [ ] **Step 1: Write the failing tests**

```python
def test_requires_api_key(client):
    response = client.post("/api/session/generations", headers=TOKEN, json=VALID)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "no_api_key"

def test_at_least_one_kind_is_required(...):
    # generate_html=False, generate_quiz=False -> 422 "Select HTML, quiz, or both."

def test_job_is_scoped_to_session(...):
    # create job with token A; GET with token B -> 404

def test_second_active_job_is_rejected(...):
    # blocker Event in fake worker -> 409 job_in_progress
```

Use a fake worker function that blocks on `threading.Event` so the tests never call a model.

- [ ] **Step 2: Run and confirm failure**

Run: `.venv/Scripts/python.exe -m pytest tests/api/test_jobs.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement the job model, validation, and runner**

Validation: lesson exists (404 otherwise); names non-empty and ≤300 chars; `1 <= question_count <= 20`; difficulty in the literal set; at least one kind. Rate limit: more than 10 timestamps in the last 3600 seconds → 429 `rate_limited`. Queue: `active_count >= 10` → 429 `busy`. Per-session active job → 409 `job_in_progress`. Job TTL eviction 3600 seconds.

- [ ] **Step 4: Run the tests**

Run: `.venv/Scripts/python.exe -m pytest tests/api/test_jobs.py -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add src/dashboard/api tests/api/test_jobs.py
git commit -m "feat(api): add generation job runner and validation"
```

---

### Task 8: Generation execution, source resolution, history save

**Files:**
- Modify: `src/dashboard/api/jobs.py`, `src/dashboard/api/context.py`
- Test: `tests/api/test_generation.py`

**Interfaces:**
- Consumes: `SourceResolver`, `generate_lesson`, `generate_quiz`, `GenerationStore.save_generation`, `DeepSeekProvider`.
- Produces: a completed `Job` with per-kind results and these exact errors: `Could not load the lesson source: {exc}`, `This lesson has no usable source.`, `This Notion page is not published; generation is unavailable.`, `Generated, but could not save to history: {exc}`.

- [ ] **Step 1: Write the failing tests**

```python
def test_generates_lesson_and_quiz_and_saves_history(generation_client):
    job = wait_for_job(generation_client, TOKEN, start_job(...))
    assert job["stage"] == "done"
    assert job["lesson"]["status"] == "succeeded"
    assert job["quiz"]["status"] == "succeeded"
    rows = GenerationStore(settings.sqlite_path).list_recent()
    assert [row["kind"] for row in rows] == ["quiz", "lesson"]

def test_one_kind_can_fail_while_the_other_succeeds(...):
    ...

def test_unpublished_notion_is_reported_without_calling_the_model(...):
    ...

def test_no_usable_source_is_reported(...):
    ...

def test_history_failure_is_a_warning_not_a_failed_generation(...):
    ...
```

Use a fake provider returning valid lesson/quiz JSON and a counting fake store for the history-failure case.

- [ ] **Step 2: Run and confirm failure**

Run: `.venv/Scripts/python.exe -m pytest tests/api/test_generation.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement the worker**

Resolve source with the session cache (only cache published non-empty text). Build the provider per job from session key and model. Truncation and prompt logic stay inside the existing generators. Save history after each success. Catch `GenerationError` / `QuizGenerationError` per kind; catch unexpected exceptions into `failed` with `str(exc)`. Always end in `stage = "done"` and clear `active_job_id` in `finally`.

- [ ] **Step 4: Run the tests**

Run: `.venv/Scripts/python.exe -m pytest tests/api/test_generation.py -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add src/dashboard/api tests/api/test_generation.py
git commit -m "feat(api): run lesson and quiz generation jobs"
```

---

### Task 9: Downloads and history endpoints

**Files:**
- Modify: `src/dashboard/api/routes.py`
- Test: `tests/api/test_downloads.py`, `tests/api/test_history.py`

**Interfaces:**
- Produces: `GET /api/jobs/{job_id}/download/html` → `text/html` attachment named `safe_filename(lesson_name, ".html")`; `GET /api/jobs/{job_id}/download/quiz` → the TMC `.xlsx` attachment; `GET /api/history` → `{"rows": [{lesson_name, kind, prompt_version, model, tokens_in, tokens_out, created_at}]}` newest first, limit 100.

- [ ] **Step 1: Write the failing tests**

```python
def test_download_html_is_standalone_and_sanitised(...):
    response = client.get(f"/api/jobs/{job_id}/download/html", headers=TOKEN)
    assert response.headers["content-disposition"].endswith('.html"')
    assert "<script>" not in response.text

def test_download_quiz_is_an_xlsx(...):
    assert response.content[:2] == b"PK"

def test_download_from_another_session_is_404(...):
    ...

def test_history_matches_generation_rows(...):
    ...
```

- [ ] **Step 2: Run and confirm failure**

Run: `.venv/Scripts/python.exe -m pytest tests/api/test_downloads.py tests/api/test_history.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement the endpoints**

Use `build_lesson_html`, `build_quiz_workbook`, `safe_filename`. Reject jobs that are not `succeeded` with 409. History maps the six display fields; the client formats tokens.

- [ ] **Step 4: Run the tests**

Run: `.venv/Scripts/python.exe -m pytest tests/api/test_downloads.py tests/api/test_history.py -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add src/dashboard/api tests/api/test_downloads.py tests/api/test_history.py
git commit -m "feat(api): add artifact downloads and history"
```

---

### Task 10: Frontend shell, routing, catalog, reload

**Files:**
- Create: `web/assets/api.js`, `web/assets/state.js`, `web/assets/dom.js`, `web/assets/app.js`
- Modify: `web/index.html`, `web/assets/styles.css`
- Test: `tests/api/test_static.py`

**Interfaces:**
- Produces: `api.js` exports `createSession()`, `request(path, options)`, `getCatalog()`, `reload()`; `state.js` exports `state` and `resetForCourse()`, `applyFinder()`, `resetForCohort()`, `toggleNode()`, `selectLesson()`; `app.js` boots, creates a session, loads catalog, routes `#/curriculum`, `#/history`, `#/settings`.
- DOM ids: `#app`, `#nav-curriculum`, `#nav-history`, `#nav-settings`, `#data-source`, `#reload-data`, `#counts`, `#global-banner`, `#view-curriculum`, `#view-history`, `#view-settings`.

- [ ] **Step 1: Write the failing structural test**

```python
def test_index_contains_the_shell_ids():
    body = TestClient(create_app()).get("/").text
    for element_id in ("nav-curriculum", "reload-data", "counts", "global-banner"):
        assert f'id="{element_id}"' in body
```

- [ ] **Step 2: Run and confirm failure**

Run: `.venv/Scripts/python.exe -m pytest tests/api/test_static.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement the shell**

Sidebar: app name, three nav buttons, data-source caption, `Reload data`. Main: title, subtitle, banner, counts line, three view containers. `request()` sends `X-Session-Token`, parses the error envelope, and on 401 creates a new session and shows Settings as unconfigured once (no retry loop). Reload calls the API then refetches the catalog.

- [ ] **Step 4: Run the test**

Run: `.venv/Scripts/python.exe -m pytest tests/api/test_static.py -q`
Expected: pass.

- [ ] **Step 5: Manual check**

Run the server (`.venv/Scripts/python.exe -m uvicorn dashboard.api.main:app --port 8000`), open `http://localhost:8000`. Confirm nav switches views, counts and source appear, Reload keeps the page working.

- [ ] **Step 6: Commit**

```bash
git add web tests/api/test_static.py
git commit -m "feat(web): add app shell, routing, catalog, and reload"
```

---

### Task 11: Curriculum filters and tree

**Files:**
- Create: `web/assets/views/curriculum.js`
- Modify: `web/index.html`, `web/assets/state.js`, `web/assets/app.js`
- Test: manual checklist entry (no JS harness)

**Interfaces:**
- Consumes: `state.catalog`, `getTracks(courseId)`, `getModules(trackId)`, `getChapters(moduleId)`, `getLessons(chapterId)`, `getJourneys(trackId)`.
- Produces: DOM `#find-cohort`, `#course-select`, `#cohort-select`, `#tree`; transitions per spec §7.2.

- [ ] **Step 1: Implement the filter bar and tree**

Filters in order: `Find a cohort (any course)`, `Course / Curriculum`, `Cohort`. Placeholders and labels come from the catalog. Tree rows are `<button>`s with indentation by depth, `▸`/`▾`, `aria-expanded`. Fetch children only when expanding. Show `Tracks linked to this curriculum (course_contents).`, `No authored lessons yet.`, `Journeys (derived from lesson links): …`, the unassigned-cohort explanation, `Select a cohort to view its curriculum.`, and `No courses or cohorts available.`.

- [ ] **Step 2: Manual check against the Streamlit app**

Open both apps side by side with sample data. Check: finder sets course and cohort; course switch clears cohort, tree, and selection; cohort switch clears tree and selection; manual cohort change clears the finder; placeholder selection clears the finder; unassigned cohorts are reachable; duplicate names show ids; expanding track/module/chapter reveals the next level; journeys appear only for open tracks.

- [ ] **Step 3: Commit**

```bash
git add web
git commit -m "feat(web): add curriculum filters and lazy tree"
```

---

### Task 12: Lesson panel, activities, and generation options

**Files:**
- Create: `web/assets/views/generation.js` (panel part)
- Modify: `web/index.html`, `web/assets/state.js`, `web/assets/views/curriculum.js`
- Test: manual checklist entry

**Interfaces:**
- Consumes: `getLesson(lessonId)`; `state.config.configured`.
- Produces: DOM `#lesson-card`, `#activities`, `#generate-html`, `#generate-quiz`, `#question-mode`, `#question-custom`, `#difficulty`, `#generate-button`, `#job-status`.

- [ ] **Step 1: Implement the panel**

Show `Generate Content for Lesson`; no-key warning; `Select a lesson from the tree.` when nothing is selected; lesson name, breadcrumb joined with `" / "`, `Strapi lesson ID: {id}`; activities table with an `Open` link; `No activities linked to this lesson.` or the activity error. Options: both checkboxes checked; `Number of Questions` `5/8/10/Custom`; custom input 1–20 default 8; `Difficulty Level` `Beginner/Intermediate/Advanced/Mixed` default Mixed; Generate disabled without a key.

- [ ] **Step 2: Manual check**

Select a lesson; confirm the panel matches; select another lesson and confirm the first lesson's activities are replaced; confirm lesson content is never displayed; switch cohorts and confirm the panel empties.

- [ ] **Step 3: Commit**

```bash
git add web
git commit -m "feat(web): add lesson panel and generation options"
```

---

### Task 13: Generation run, tabs, preview, downloads, quiz rendering

**Files:**
- Create: `web/assets/views/output.js`, `web/assets/quiz.js`
- Modify: `web/assets/views/generation.js`, `web/index.html`
- Test: manual checklist entry

**Interfaces:**
- Consumes: `POST /api/session/generations`, `GET /api/jobs/{id}` every 1000 ms, download URLs.
- Produces: DOM `#output-tabs`, `#output-html`, `#output-quiz`, `#download-html`, `#download-quiz`, metadata captions.

- [ ] **Step 1: Implement generation**

Validate at least one kind client-side with `Select HTML, quiz, or both.` Post, then poll. Stage text: `Loading source...`, `Generating lesson...`, `Generating quiz...`. Disable the button while running. Show per-kind errors. On success: `{model} · {prompt_version} · {in} in / {out} out tokens`; HTML preview in an iframe with `sandbox` and `srcdoc` (no `allow-scripts`); `Edit` disabled; downloads. Quiz: `Q{n}. {question}`, first open, `A.`–`D.` options, `Correct: {letter}. {text}`, `If correct: …`, `If incorrect: …` only when different, `Difficulty: {level}`.

- [ ] **Step 2: Manual check against the Streamlit app**

Generate with a real key (or a fake provider via a local test route) both kinds; check stages, output, downloads, one-kind failure, no-source error, and that switching lessons hides the other lesson's output.

- [ ] **Step 3: Commit**

```bash
git add web
git commit -m "feat(web): add generation polling, previews, downloads, and quiz view"
```

---

### Task 14: History and Settings views

**Files:**
- Create: `web/assets/views/history.js`, `web/assets/views/settings.js`
- Modify: `web/assets/app.js`, `web/index.html`
- Test: manual checklist entry

**Interfaces:**
- Consumes: `GET /api/history`, `GET/PUT /api/session/config`.
- Produces: DOM `#history-table`, `#settings-status`, `#settings-model`, `#settings-key`, `#settings-clear`, `#save-settings`, `#settings-saved`.

- [ ] **Step 1: Implement History**

Empty: `No generations yet. Generate a lesson or quiz to start the history.` Columns: Lesson, Kind, Prompt, Model, Tokens (`in / out`), Created (UTC); newest first.

- [ ] **Step 2: Implement Settings**

Status `Configured for this session` / `Not configured`; warning when unset; current model and base URL; form fields; exact validation messages; success `Settings saved for this session.`; blank key keeps; clear removes; key field always blank after save and never displays a stored key.

- [ ] **Step 3: Manual check**

Save, keep, and clear a key; confirm the Generate button enables/disables; refresh the page and confirm the key is lost (parity); open a second tab and confirm independent status; check History after a generation.

- [ ] **Step 4: Commit**

```bash
git add web
git commit -m "feat(web): add history and settings views"
```

---

### Task 15: Full parity verification and fixes

**Files:**
- Create: `docs/superpowers/plans/2026-11-12-parity-checklist.md`
- Modify: any new files needed for gaps; no Streamlit files
- Test: all tests

**Interfaces:**
- Consumes: every earlier task.

- [ ] **Step 1: Run the full test suite**

Run: `.venv/Scripts/python.exe -m pytest -q`
Expected: all existing tests plus the new API tests pass. Record the count.

- [ ] **Step 2: Write the parity checklist**

Map each Streamlit test in `tests/test_explorer.py` and `tests/test_settings_ui.py` to a manual browser step, plus the Review Focus items. Include the exact expected strings.

- [ ] **Step 3: Perform the side-by-side pass**

Run Streamlit on 8501 and the new app on 8000 with the same sample data; tick every checklist item. Fix gaps in the new app only; if a fix would require editing Streamlit files, stop and ask.

- [ ] **Step 4: Commit**

```bash
git add docs/superpowers/plans/2026-11-12-parity-checklist.md web src/dashboard/api tests/api
git commit -m "test: add parity checklist and close gaps"
```

---

### Task 16: Render deployment files

**Files:**
- Create: `Dockerfile`, `render.yaml`, `DEPLOYMENT-FASTAPI.md`
- Modify: `notes.md` (decision rows), `docs/superpowers/specs/2026-11-12-fastapi-html-frontend-design.md` (status)
- Test: local Docker build if Docker is available; otherwise TestClient plus documented deploy steps

**Interfaces:**
- Produces: a Render Docker service with health check `/api/health`, one worker, env vars listed in the spec §11.

- [ ] **Step 1: Write the Dockerfile**

Base `python:3.12-slim`; copy `requirements.txt` and `requirements-api.txt`; install both; copy `src`, `web`, `prompts`, `data`; `ENV PYTHONPATH=/app/src`; command `uvicorn dashboard.api.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1`.

- [ ] **Step 2: Write `render.yaml`**

Type `web`, runtime `docker`, plan `free`, health check `/api/health`, branch `HuzaifaZaidi/Version3` (owner edits if different), env vars `METABASE_URL` and `METABASE_API_KEY` as `sync: false`, model/base URL defaults, `APP_DB_PATH=data/app.sqlite3`.

- [ ] **Step 3: Verify locally**

Run the container (or `uvicorn` directly) and check `/`, `/api/health`, and a catalog request. Confirm no key is present in HTML responses.

- [ ] **Step 4: Write `DEPLOYMENT-FASTAPI.md`**

Steps: create the Render Blueprint from the repo, set the two Metabase secrets, deploy, open the URL, verify LIVE vs SAMPLE, Settings key entry, generation, downloads, history. Note free-tier sleep, ephemeral history, and re-entering the key after sleep.

- [ ] **Step 5: Update notes and spec status**

Add decisions: Render free; `requirements-api.txt`; tab-scoped token; manual browser testing; deployment path. Mark the spec `accepted — implemented`.

- [ ] **Step 6: Commit**

```bash
git add Dockerfile render.yaml DEPLOYMENT-FASTAPI.md notes.md docs/superpowers
git commit -m "feat: add Render deployment for the FastAPI frontend"
```
