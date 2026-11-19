# Design — FastAPI + HTML/CSS/JS frontend with full parity

Date: 2026-11-12. Status: accepted — implemented locally; Render
deployment pending the owner's account access.

**Amendment 2026-11-19:** added quiz review. Each generated question can
be accepted or rejected, only accepted questions are exported, the Excel
download is curated, and a reviewed JSON download is provided as the
handoff for the future quiz-service integration. The external service
connection is deferred because its contract is not known. This supersedes
the "no new features" non-goal for this request.

**Amendment 2026-11-13:** the TL mandated the frontend stack. The
presentation layer is now React 18 + React Router v6 + React Query +
Tailwind CSS v4 + shadcn/ui (Radix, cmdk), built with Vite into `web/`.
This supersedes the plain HTML/CSS/JS decision in §4. The API contract,
parity inventory, session rules, security rules, and deployment target are
unchanged.
Owner: HuzaifaZaidi. Reviewed by: TL (concept only).

## 1. Intent

Replace the Streamlit presentation layer with a FastAPI backend and a
plain HTML/CSS/JS frontend, keeping **every behaviour of the current app**
and adding none. The existing Streamlit app stays deployed and untouched
until the new app reaches parity and is verified.

Why: the TL asked for an HTML/CSS frontend. The user chose the decoupled
architecture, full parity, no extra features.

## 2. Goals, non-goals, anti-goals

**Goals**

- Every screen, control, message, validation, and download the Streamlit
  app has today, with the same data and the same generation behaviour.
- Reuse `repositories`, `services`, `ai`, `storage`, and `prompts` without
  copying business logic.
- One publicly reachable FastAPI service serving both the API and the
  static frontend.
- Parity verified by automated tests, with the Streamlit app available
  side by side for manual comparison.

**Non-goals**

- No new features, screens, fields, models, prompts, or data sources.
- No login, SSO, user accounts, or per-user history. Access is public,
  like the Streamlit link today.
- No changes to the read-only source databases.
- No publishing to Strapi.
- No redesign of the information architecture; styling only.

**Anti-goals (would make this a failure even if it works)**

- Exposing the Metabase key, a DeepSeek key, or lesson source text to the
  browser or logs.
- Losing the per-session DeepSeek key isolation.
- Changing prompts, schemas, source priority, quiz validation, or export
  formats.
- Shipping a half-parity app and calling it done.
- Modifying or breaking the current Streamlit deployment before cutover.

## 3. Constraints

- Python 3.12; existing dependencies. New dependencies need the user's
  approval (CLAUDE.md).
- Source data read-only; no student-identifiable data leaves the host.
- Public URL; no auth (user's explicit choice).
- Generation is synchronous and can exceed proxy request timeouts.
- One process/worker is assumed because sessions are in memory and SQLite
  is the history store. The host may sleep; sessions and history are
  therefore ephemeral, as they are today.
- The Streamlit app remains the reference implementation until parity is
  verified.

## 4. Approaches considered

| # | Approach | Trade-off | Verdict |
|---|---|---|---|
| A | Restyle Streamlit with injected CSS/HTML | 1–2 days, no architecture change, still Streamlit chrome | Rejected — not an HTML/CSS frontend |
| B | Standalone HTML/CSS prototype | 1–2 days, zero risk, no real data or generation | Rejected — not functional |
| C | One custom component inside Streamlit | 2–4 days, real HTML/CSS for one screen | Rejected — not full parity |
| D | FastAPI + HTML/CSS/JS, full parity | Weeks, new deployment, real frontend | **Chosen by the user** |

Decisions inside D:

1. **Plain HTML/CSS/JS, no framework, no build step.** ES modules, template
   literals, one stylesheet. Why: parity is widget-level, not
   component-tree-level; this avoids npm, a bundler, and a second
   toolchain. React would make state easier but adds dependencies and
   build/deploy complexity.
2. **One FastAPI service serves the static frontend.** One URL, one
   deploy, no CORS. Why: least operational surface; public access makes
   CORS mistakes a likely first-day failure.
3. **Server-side in-memory sessions keyed by a tab-scoped token.** Why:
   matches today's "key lives only for this tab, lost on refresh or
   restart". The key is never in `localStorage` or any persistent browser
   storage.
4. **Background job + polling for generation.** Why: host proxies often
   kill long requests; polling also gives the stage messages the current
   spinners show.
5. **Keep the Streamlit app deployed and unmodified.** Why: user
   requirement; it is the fallback and the comparison baseline.

## 5. Architecture

```
Browser
  │ HTTPS, same origin
  ▼
┌────────────────────────────────────────────────────────────┐
│ One FastAPI process (uvicorn, 1 worker)                    │
│                                                            │
│  /                → web/index.html, web/assets/*           │
│  /api/*           → routes                                 │
│  session store    → in-memory, keyed by tab token header   │
│  job runner       → thread pool + queue                    │
│  repository       → built once, same as st.cache_resource  │
│                                                            │
│  data/app.sqlite3 (generation history)                     │
└───────────┬───────────────────────────────┬────────────────┘
            │ HTTPS                         │ HTTPS
            ▼                               ▼
      Metabase API                    DeepSeek API
```

Repository layout:

```
src/dashboard/            existing, unchanged
  api/
    main.py               FastAPI app, static mount, lifespan
    routes.py             endpoints
    schemas.py            request/response models
    labels.py             course/track/cohort label formatting
    sessions.py           session store, cookie handling
    jobs.py               job runner, stages, TTLs, rate limits
    errors.py             error envelope
web/
  index.html
  assets/app.js           ES module entry
  assets/state.js         frontend state + transitions
  assets/api.js           fetch wrapper
  assets/views/*.js       curriculum, history, settings
  assets/styles.css
tests/api/                new API tests
Dockerfile                new, for the new service
DEPLOYMENT-FASTAPI.md     new
```

`src/dashboard/ui/` and `app.py` are not imported by the new app. The
Streamlit tests keep running because Streamlit remains installed.

## 6. Backend design

### 6.1 Reused modules (no behavioural change)

`ExplorerService`, `TreeLoader`, `SourceResolver`, `generate_lesson`,
`generate_quiz`, `GenerationStore`, `build_lesson_html`,
`build_quiz_workbook`, `safe_filename`, `build_repository`,
`load_settings`, `DeepSeekProvider`, all models and schemas.

`load_settings()` is safe outside Streamlit: `_read_secrets()` catches the
exception and returns `{}`. The API uses environment variables / `.env`.

### 6.2 API contract

Same origin, JSON, errors as
`{"error": {"code": "...", "message": "..."}}`. No stack traces, keys,
or source text in errors.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/catalog` | source, error, counts, courses, unassigned cohorts, all course–cohort pairs (for the finder) |
| POST | `/api/reload` | rebuild repository (Streamlit "Reload data"), then the client refetches catalog |
| GET | `/api/courses/{id}/tracks` | tracks for a course, with display labels |
| GET | `/api/tracks/{id}/modules` | modules (lazy, only when expanded) |
| GET | `/api/modules/{id}/chapters` | chapters (lazy) |
| GET | `/api/chapters/{id}/lessons` | lessons (lazy) |
| GET | `/api/tracks/{id}/journeys` | derived journeys (only when the track is open) |
| GET | `/api/lessons/{id}` | lesson name/id + activities; never lesson content |
| POST | `/api/session` | create a tab-scoped session; returns the token |
| GET | `/api/session/config` | `{configured, model, base_url}` |
| PUT | `/api/session/config` | `{model, api_key?, clear_key}`; same validations as Settings |
| POST | `/api/session/generations` | start a job; 202 `{job_id}` |
| GET | `/api/jobs/{job_id}` | stage, per-kind status, results, errors |
| GET | `/api/jobs/{job_id}/download/html` | standalone HTML attachment |
| GET | `/api/jobs/{job_id}/download/quiz` | TMC `.xlsx` attachment |
| GET | `/api/history` | recent 100 generations |
| GET | `/api/health` | liveness |

Details:

- **Catalog** includes `source: "live"|"sample"`, `error` (the Metabase
  failure text shown in the banner), and `counts` matching the current
  counts line. Labels are computed server-side with the same duplicate
  rules as the Streamlit UI (`· #id`, track type, cohort disambiguators).
  `labels.py` is a copy of the pure formatting helpers, not an import of
  `dashboard.ui`, so the API never depends on Streamlit.
- **Generate request**:
  `{lesson_id, track_name, module_name, chapter_name, generate_html,
  generate_quiz, question_count, difficulty}`. At least one kind; count
  1–20; difficulty in `beginner|intermediate|advanced|mixed`; names
  non-empty and length-capped. No API key → `409 no_api_key`.
- **Job stages**: `loading_source`, `generating_lesson`,
  `generating_quiz`, `done`. Per-kind result:
  `{status, error, model, prompt_version, tokens_in, tokens_out,
  full_html, quiz_doc, source_kind, history_warning}`. One kind may fail
  while the other succeeds, as today.
- **Exact messages** (copied): `Select a lesson from the tree.`,
  `This lesson has no usable source.`,
  `This Notion page is not published; generation is unavailable.`,
  `Could not load the lesson source: {exc}`,
  `Generated, but could not save to history: {exc}`,
  `Select HTML, quiz, or both.`
- **History** returns the same six display fields in the same order;
  the client formats tokens as `in / out`.
- **Downloads** use the stored result, `build_lesson_html` /
  `build_quiz_workbook`, and `safe_filename`; the quiz file keeps the
  20-column TMC format and formula-injection protection.

### 6.3 Repository lifecycle

Built once at startup via `build_repository(settings, sample_path)`.
`POST /api/reload` rebuilds it under a lock. The startup error and the
live/sample choice are stored and returned by `/api/catalog`, matching
`st.cache_resource` + "Reload data".

### 6.4 Sessions

Literal parity with Streamlit session state, which this project documents
as tab-scoped and cleared by a page reload (`DEPLOYMENT.md`: "A reload or
reboot clears the session key"; the user enters it again).

- The page calls `POST /api/session` on load and receives a random
  32-byte token. The token lives **only in a JavaScript variable** for
  the life of the page and is sent as `X-Session-Token`.
- No cookie, `sessionStorage`, or `localStorage`. A refresh starts a new
  session, a second tab has its own session, and closing the tab ends
  reachability. Idle sessions are evicted server-side.
- Store: `token → {api_key, model, resolved_sources, activities, jobs,
  last_seen}` under a lock.
- `resolved_sources` caches only successful, published, non-empty
  resolutions (same condition as today). `activities` caches results,
  including failures with their message.
- The provider is constructed per generation request from the session
  key and model; never shared.
- Process restart or host sleep loses keys — identical to today's
  "reload or reboot clears the session key".

### 6.5 Jobs and limits

- Thread pool, max 2 generation jobs at once; one active job per
  session; bounded queue.
- Jobs are in-memory and session-scoped. A job id from another session
  returns 404.
- Per-session generation rate limit and per-IP request limit; 429 when
  exceeded. Defaults are builder decisions; all limits configurable and
  disableable. This is an abuse guard for a public URL, not a feature.
- Finished jobs are evicted after a short TTL. History lives in SQLite.

### 6.6 Static serving

`GET /` returns `web/index.html`; `/assets/*` serves CSS/JS. No external
CDN, fonts, or scripts. API routes take precedence.

## 7. Frontend design

### 7.1 Shell and routing

Sidebar with the app name, navigation (`Curriculum`,
`Generation History`, `Settings`), the data-source caption
(`Data: LIVE Metabase` / `Data: SAMPLE (synthetic)`), and
`Reload data`. Main area with the title, subtitle, optional Metabase
warning banner, and the counts line.

Navigation is client-side (hash routes `#/curriculum`, `#/history`,
`#/settings`). It is a presentation choice, not a new feature.

### 7.2 State model

```js
state = {
  view, catalog,                  // source, error, counts, pairs
  courseId, cohortId,             // current selection
  finder: {value, last},          // "Find a cohort (any course)"
  expanded: Set,                  // "track:1", "module:2", ...
  selected: {track, module, chapter, lesson} | null,
  activities,                     // per selected lesson
  generated: {lessonId, lesson, quiz} | null,
  job: {id, stage, results} | null,
  config: {configured, model, baseUrl},
}
```

Transitions replicate today's session-state rules:

- Finder selection sets course and cohort, clears expansion and selection.
- Course change clears expansion and selection, clears the finder value,
  and starts the new course at the cohort placeholder.
- Manual cohort change clears the finder value.
- Choosing the cohort placeholder clears the finder value.
- Cohort/course change never restores a previous tree.
- Selecting a lesson loads activities; lesson source text is never shown.

### 7.3 Curriculum view

Filter bar: `Find a cohort (any course)`, `Course / Curriculum`,
`Cohort` (labels and placeholders exactly as today; current Streamlit's
incidental restore of a previously visited course's cohort is not a
parity requirement — every course starts at the placeholder).

Tree pane: `Curriculum Explorer`; indentation per level; open/closed
arrows; same labels (`name · #id`, duplicate track type/id); course
caption `Tracks linked to this curriculum (course_contents).`; note
`No authored lessons yet.`; journeys caption
`Journeys (derived from lesson links): …`; unassigned-cohort
explanation; `Select a cohort to view its curriculum.`; empty
repository message.

Generation pane: `Generate Content for Lesson`; no-key warning; lesson
card with breadcrumb and `Strapi lesson ID`; activities table with an
`Open` link column; HTML and quiz checkboxes (both checked); question
count `5 / 8 / 10 / Custom` with a 1–20 input; difficulty
`Beginner / Intermediate / Advanced / Mixed` (Mixed default);
`Generate Content`, disabled without a key.

While a job runs: stage text (`Loading source...`,
`Generating lesson...`, `Generating quiz...`), controls disabled; the
page must not freeze. Tabs `Generated HTML` / `Generated Quiz` always
render, with their current empty messages. On success: metadata caption,
HTML preview, `Edit` disabled, `Download HTML`; quiz rendering exactly
as today (Q1 open, A–D, `Correct: …`, conditional
`If correct:` / `If incorrect:`, `Difficulty:`), `Download Excel`.

### 7.4 History view

`Generation History`; empty message
`No generations yet. Generate a lesson or quiz to start the history.`;
table with Lesson, Kind, Prompt, Model, Tokens (`in / out`),
Created (UTC), newest first, 100 rows.

### 7.5 Settings view

`Settings`; key status (`Configured for this session` /
`Not configured`); warning when unset; current model and base URL;
form with model, password key field, clear-key checkbox,
`Save settings`; exact validations and messages (model pattern,
whitespace in key, clear + new key, blank key keeps); success message;
key never displayed or returned.

### 7.6 Styling and accessibility

One stylesheet with design tokens; sidebar + two-pane layout collapsing
to one column on mobile; system fonts; visible focus; tree rows are
buttons with `aria-expanded`; labels tied to inputs; colour contrast
meeting WCAG AA. Visual design is new; content, wording, and behaviour
are not.

## 8. Parity inventory

| Area | Items that must match |
|---|---|
| Shell | title, subtitle, sidebar nav, data-source caption, counts line, Metabase warning, reload |
| Filters | finder (all courses, including unassigned), course list, cohort list per course, placeholders, label disambiguation, reset rules |
| Tree | cohort → course → tracks → modules → chapters → lessons, lazy loading, expand/collapse, arrows, indentation, duplicate labels, empty-node hiding, "No authored lessons yet.", journeys, unassigned explanation |
| Lesson panel | breadcrumb, Strapi id, activities table and link, activity-empty text, activity-load failure text, no source text displayed |
| Generation options | both checkboxes default on; at-least-one validation; 5/8/10/Custom; custom 1–20 default 8; difficulty default Mixed; disabled without key |
| Generation run | stage messages, source errors, unpublished Notion, generation errors, per-kind success/failure, history-save warning |
| Output | tabs, empty messages, metadata caption, HTML preview, disabled Edit, download HTML, quiz rendering, download Excel |
| History | columns, order, token format, empty message, limit 100 |
| Settings | status, model, base URL, save/keep/clear, all validation messages, key never shown |
| Data | live vs sample, fallback error, counts, read-only |
| Exports | standalone sanitised HTML; TMC 20-column `.xlsx` with 1-based `CorAns`, Group = lesson name, formula-like cells forced to text |

## 9. Security

- Metabase credentials only on the server; the browser never receives
  them or any lesson source text before generation.
- DeepSeek key only in the server-side session; never in URLs, HTML,
  JavaScript, logs, history rows, or responses.
- All generated HTML is sanitised with the existing allowlist before
  preview/export (no scripts, iframes, styles, event handlers).
- Preview uses a sandboxed iframe.
- Inputs validated server-side; no endpoint accepts a user-supplied URL
  for fetching.
- Rate limits, concurrency cap, job TTL, session eviction; no stack
  traces in responses.
- The session token is a bearer token in a custom header, never a
  cookie, so there is no CSRF surface. Because it is readable by page
  JavaScript, a strict Content-Security-Policy and a no-third-party-script
  rule are required to limit XSS exposure.
- Security review required before cutover.

## 10. Testing

- Existing 197 tests stay; the Streamlit app remains installed.
- New API tests (`fastapi.testclient`) with the existing fake
  repositories/providers: catalog, labels, lazy tree endpoints, lesson
  details, settings validations, session isolation, generation job
  success/partial failure/errors, history save warning, downloads
  (HTML/XLSX contents), reload, rate limits, no-key 409.
- Browser tests with Playwright (new dependency; needs approval) for
  the state transitions API tests cannot see: finder sets course and
  cohort, course/cohort switches clear expansion and selection,
  expanding the tree, selecting a lesson, tabs, downloads, and the
  session rules (a refresh loses the key; two tabs are independent).
- Manual parity sign-off against the running Streamlit app before
  cutover.
- If Playwright is not approved, the design falls back to a written
  manual acceptance checklist; the plan must say so explicitly.

## 11. Deployment

Pattern 1 from the deployment discussion: one public FastAPI service
serving API + static assets.

- **Host:** Render's free web service is the proposed target (user
  question, 2026-11-12). It runs a single container instance with
  background threads while awake, which fits the design; it is not
  serverless or autoscaled. Free-tier consequences: the service spins
  down after inactivity, so the first request after idle pays a cold
  start; in-memory sessions (including the DeepSeek key) are lost
  whenever it sleeps; and `data/app.sqlite3` resets on every spin-down
  or deploy because the filesystem is ephemeral. These are the same
  class of limitation as Streamlit Community Cloud sleep and match the
  documented "history resets on reboot/redeploy" behaviour. Confirm the
  current free-tier limits on Render's pricing page before
  provisioning; durable history would need a paid instance with a
  persistent disk.
- `uvicorn dashboard.api.main:app --host 0.0.0.0 --port $PORT
  --workers 1`; Dockerfile or platform buildpack.
- **Dependencies:** `requirements-api.txt` (FastAPI, Uvicorn), used only
  by the new Dockerfile. `requirements.txt`, `pyproject.toml`,
  `runtime.txt`, and the Streamlit deployment are not touched, so
  Streamlit Community Cloud never rebuilds the reference app. Requires
  explicit user approval.
- Environment: `METABASE_URL`, `METABASE_API_KEY`, `DEEPSEEK_BASE_URL`,
  `DEEPSEEK_MODEL`, `HTML_CDN_BASE_URL`, `APP_DB_PATH`, rate-limit
  settings. No DeepSeek key server-side.
- **Credentials and outbound access:** the new host needs the same
  Metabase values currently held in Streamlit Cloud secrets, plus
  outbound access to Metabase, the source hosts (Notion, Gist, Google
  Drive), and DeepSeek. There is no `.env` in this worktree, so live
  verification requires those values to be supplied; without them the
  app falls back to sample data exactly as today.
- Persistent volume for `data/app.sqlite3` where available; otherwise
  history resets on redeploy, as today.
- `/api/health` for the platform.
- Public URL, no auth; rate limits and edge protection as guards.
- The Streamlit Cloud app remains deployed. Cutover only after sign-off;
  no deletion of the Streamlit code in this project.
- `DEPLOYMENT-FASTAPI.md` documents the new steps.

## 12. Delivery phases and estimate

| Phase | Content | Estimate |
|---|---|---|
| 0 | Scaffold API + static shell + Dockerfile; catalog and tree endpoints deployed read-only | 3–5 days |
| 1 | Curriculum view parity: filters, finder, lazy tree, labels, resets | 5–7 days |
| 2 | Settings/session parity | 1–2 days |
| 3 | Generation jobs, stages, preview, downloads | 4–6 days |
| 4 | History, reload, error states | 1–2 days |
| 5 | API tests + browser tests + manual parity | 4–6 days |
| 6 | Deployment hardening, security review, side-by-side verification | 2–3 days |

**Total: roughly 4–6 weeks for one developer working full-time.** This is
not a few-days task. Phase 0 produces something public and clickable in
about a working week, but generation, settings, history, tests, and
hardening are what make it parity.

## 13. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Host proxy kills long generation requests | Job + polling, no request waits on the model |
| Free-tier sleep during a generation | Polling keeps the instance awake; if the tab closes mid-job the job is lost, no history row is written, and the user retries |
| Public abuse or one user blocking others | Rate limits, job cap, concurrency semaphore, single worker |
| Restart/sleep loses keys | Accepted; same as today; message tells the user to re-enter |
| SQLite locking / lost history | One worker; persistent volume where available |
| Parity drift between two UIs | Parity inventory + side-by-side verification + tests |
| Frontend JS complexity | Small ES modules, one view per file, no framework |
| Sensitive data leaks in errors/logs | Error envelope, no keys or source text in logs, security review |
| New dependencies for tests | Ask before installing; fall back to manual checklist |

## 14. Left to the builder

Sensible defaults, documented in `notes.md` when chosen:

- Rate-limit numbers, job/session TTLs, queue size.
- Session store implementation details (dict vs OrderedDict, lock type).
- Static asset layout and CSS token names.
- Whether to upgrade to a paid instance with a persistent disk for
  durable history; free-tier Render resets it.
- Frontend rendering details (escaping helper, event delegation).
- Whether Playwright is installed or manual acceptance is used.

## 15. Acceptance criteria

1. Side-by-side comparison finds no missing control, message, validation,
   or download.
2. Live Metabase, sample fallback, and the fallback warning behave the
   same.
3. Generation without a key is blocked with the same warning; with a key
   both kinds generate, preview, save history, and download.
4. Settings keep/clear/validate exactly as today, per session and
   isolated between browsers.
5. History shows the same six columns and formats.
6. No key, Metabase credential, or pre-generation source text appears in
   the browser or logs.
7. The existing test suite passes; new API tests cover the parity
   inventory; browser tests (or the manual checklist) cover state
   transitions.
8. A page refresh clears the session key, and two tabs have independent
   sessions — matching today.
9. The new app is publicly reachable over HTTPS; the Streamlit app is
   still reachable and unchanged.
