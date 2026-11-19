# Project Notes — Alma Content Studio (Strapi)

Renamed from Program Internal Dashboard on 2026-11-09. The Python package
remains `program-dashboard`; the app name is UI-only.

Project 4: an AI-powered internal dashboard for the AlmaBetter program team.
Goal: explore curriculum, understand student journeys, generate and review
HTML lessons and MCQ quizzes with AI, then export.

Guiding rule: **Build it. Understand it. Test it. Explain it.**

This file is the project's durable log. Conversation context is temporary;
this file is not. Append decisions, evidence, checkpoint answers, and lessons
here as we go.

---

## 1. Verified environment (2026-11-04)

Inspected read-only. No configuration changed to establish these facts.

| Item | Value |
|---|---|
| Working directory | `C:\Users\kamra\orca\workspaces\AgenticAI_Content_dashboard\Project_setup` |
| Repository type | Git worktree (isolated checkout, shared repository) |
| Branch | `HuzaifaZaidi/Project_setup` |
| Remote | `https://github.com/HuzaifaZaidi/AgenticAI_Content_dashboard.git` |
| Python | 3.12.9 (`pip` 24.3.1) |
| Node / npm | v26.13.0 / 11.20.0 |
| Claude Code CLI | 2.1.318 |
| `python3` command | Broken Windows Store alias — use `python` |
| `jq` | Not installed — use Python for JSON work |
| DeepSeek config | `~/.claude/settings.json`, host `api.deepseek.com`, model `deepseek-flash[1m]` |
| Orca hooks | 15 hook events registered via `orca-agent-hook.exe` (Orca's own, not ours) |

Reference files live in `references/` (committed in `b1c5e3a`):

- `references/Team Projects - Build and Learn with AI.md` (26 KB)
- `references/schema.json` (1.6 MB)
- `references/schema-graph.html` (707 KB)

Do not load `schema.json` or `schema-graph.html` into model context whole.
Query them selectively with Python.

---

## 2. Verified schema facts

Source: `references/schema.json`, generated 2026-11-03. Row counts are from the
export and may be a snapshot, not live values.

| Database | Tables | Description |
|---|---|---|
| `rds-rr` | 156 | AlmaBetter app database (RDS read replica, MySQL 8.4) |
| `rds-rr-strapi` | 364 | Strapi CMS — course content and website |
| `lsq` | 47 | LeadSquared CRM (separate replica) |

Total 567 tables, 780 declared relations.

Curriculum chain tables that exist (all in `rds-rr-strapi`):

| Table | Rows |
|---|---|
| `course_lessons` | 16,973 |
| `learn_chapters` | 2,615 |
| `course_modules` | 266 |
| `modules` | 101 |
| `tracks` | 84 |
| `programme` | 5 |
| `course_lessons_learn_chapter_links` | 8,742 |
| `learn_chapters_learn_module_links` | 1,133 |
| `course_modules_learn_tracks_links` | 275 |

This is a verified chain (2026-11-04), read from the link tables' foreign keys:

```
tracks (84)
  -> course_modules_learn_tracks_links
  -> course_modules (266)
  -> learn_chapters_learn_module_links   (learn_chapter_id -> course_module_id)
  -> learn_chapters (2,615)
  -> course_lessons_learn_chapter_links
  -> course_lessons (16,973)
```

Lesson body: `course_lessons.content` (`longtext`), verified 2026-11-04 from a
5-row Metabase sample (`samples/course_lessons_probe.csv`). The content is
**Markdown**: headings, bold, code fences. At least one lesson embeds raw HTML
(a Google Sheets `<iframe>`) inside a code fence. `course_lessons.html_url` is
usually empty; when present it is a CDN filename such as `colab_<id>.html`,
not a full URL.

The chain is structurally verified. It is **not** yet verified that every link
is populated for every track. Ordering columns (`lesson_order`, `chapter_order`,
`module_order`) are `longtext`, probably ordered ID lists; unverified.

### Journey mapping (verified 2026-11-04)

`user_journeys` (25 rows) has no explicit link to `tracks`. It links directly
to `course_lessons` (5,323 link rows). Tracks are **derived** by joining:

```
user_journeys
  -> user_journeys_locked_learn_lessons_links
  -> course_lessons_learn_chapter_links
  -> learn_chapters_learn_module_links
  -> course_modules_learn_tracks_links
  -> tracks
```

Observed from `samples/journey_track_probe.csv`: 11 of 25 journeys resolve to at
least one track, ranging from 1 to 47 tracks and 12 to 1,087 lessons. The other
14 resolve to none. The category path (`short_course_categories` ->
`track_categories` -> `tracks`) returned no track names and is not used.

This is a derived grouping. It must never be presented as an explicit
assignment made by the curriculum team.

**Display label (verified 2026-11-07).** `user_journeys` has no `name`
column. Its columns are `id`, `goal_type`, `plan_type`, `created_at`,
`updated_at`, `published_at`, `created_by_id`, `updated_by_id`. The live
query selected `j.name` and failed on every track with
`Unknown column 'j.name' in 'field list'`; unit tests missed it because
the fake client returned a synthetic name. Journeys are now labelled
`{goal_type} · {plan_type} (#{id})`. The id is required because several
journey rows share one goal/plan pair (track 18 resolves to five
journeys, three of them `dataScience · pro_live`).

### Cohort and course mapping (verified 2026-11-05)

`rds-rr:cohort` has 638 rows and is described as "A batch of a programme.
`courseId` = Strapi `tracks.id`." The declared relation
`cohort.courseId -> rds-rr-strapi:tracks.id` is kind `cross-db` with the note
"checked: 100% of a 2,000-row sample matched". `courseId` is nullable (3% null
in the sample profile), so those cohorts have no course.

There is no cohort-to-track link table. Every other `cohortId` column in the
schema sits on a learner-level table (`user_subscription`,
`user_progress_table`, `coaches`, etc.).

Tracks group into programmes: `rds-rr-strapi:tracks_program_name_links`
(193 rows; 84 distinct tracks, 5 programmes; both columns are declared FKs) and
into track categories: `tracks_track_category_links` (72 rows; 72 distinct
tracks, 19 categories).

### Course-first chain (verified 2026-11-07)

Navigation is driven by the curriculum link tables, not by `cohort.courseId`
or `master_track_name`:

```
course_contents
  <- tracks_learn_content_links
tracks
components_course_cohorts
  <- user_journeys_components (component_type 'course.cohort', field 'cohort')
user_journeys
  -> user_journeys_learn_content_links          (22 rows)
  -> user_journeys_alma_x_learn_content_links   (7 rows)
course_contents
```

Both journey-to-content link tables are declared relations and are unioned.
The standard table alone leaves 204 cohorts unreachable; the AlmaX table
covers those journeys. Example: `Cohort ProX24-7` -> component 194 ->
journey 25 -> AlmaX content 9 (`AlmaX-The Last Mile(New)`) -> track 16.
Using both tables, 646 of the 668 RR cohorts reach a course content with a
linked track. The remaining 22 have no verified mapping: 20 have no
`courseId` and no journey-content link; 2 have a `courseId` but no content
link. They are shown in the separate group
`Cohorts without a verified curriculum` (D-035).

Verified live for `Cohort DS2609A`:

- RR `cohort` row `09c3f083-…`, `courseId = 33`.
- Strapi `components_course_cohorts` id 891, same UUID, name `Cohort DS2609A`.
- `user_journeys_components`: journey 33 -> component 891.
- `user_journeys_learn_content_links`: journey 33 -> course_content 34,
  `Professional Certification in AI Systems & Data Science`.
- `tracks_learn_content_links`: content 34 -> tracks 75, 76, 77, 79
  (Agentic AI Engineering, Data Intelligence Engineering, AI Forward Deployed
  Engineering, Applied AI Research).
- The old grouping (`courseId` 33 -> `master_track_name` `AI Engineering`)
  returned tracks 33, 57, 60, 62, none linked to content 34.
- Tracks 76, 77, 79 have modules and chapters, but every lesson is an empty
  placeholder: 0 content, no source column, no activity. Track 75 has three
  authored modules.
- `course_contents.track_order` for content 34 names a fifth slug,
  `deep-ai-engineering-a3s-ds-v1-uj-33`, with no linked track; ordering
  ignores it.

The chain below tracks remains the verified one above. The business `courses`
table is still not mapped to `course_contents`; the UI labels the first
selector `Course / Curriculum` and uses `course_contents` directly.

---

## 3. Open questions to verify (do not invent answers)

- [ ] Which tables in `rds-rr` hold students, enrollments, cohorts, and
      completion/progress data? How does a student link to a track or module?
- [x] Lesson body: `course_lessons.content`, Markdown. See section 2.
- [ ] Are the link tables (lesson ↔ chapter ↔ module ↔ track) fully populated,
      or are there orphaned rows?
- [ ] How will we access data: direct read-only connection, Strapi API, or an
      approved MCP server? Credentials and network access are not yet granted.
      Metabase credentials are configured, but on 2026-11-06 both database_id 2
      (rds-rr) and database_id 79 (rds-rr-strapi) returned
      `SQLNonTransientConnectionException`. The API key is accepted; Metabase
      itself cannot reach the databases. Check the Metabase database settings
      and whether the replicas are running or reachable.
- [x] What does "cohort" mean in this data model versus a Strapi `batch`?
      `rds-rr:cohort` is a batch; `courseId` points to `tracks.id`. See
      section 2.
- [ ] Does a cohort's course row map to exactly one `programme`, or several?
      `tracks_program_name_links` has 193 rows for 84 tracks and 5 programmes.
- [ ] Are all four curriculum link tables populated for every track, or are
      there orphaned rows? This still needs live data.
- [x] A usable lesson may be video- or quiz-only with no Markdown. The
      generation panel now disables Generate and explains the missing source.
      Quiz generation for those lessons remains P7.

---

## 4. Decision log

Numbered so we can reference them later.

| ID | Date | Decision | Reason |
|---|---|---|---|
| D-001 | 2026-11-04 | Reference files live in `references/` | Matches project brief; keeps repo root for application code |
| D-002 | 2026-11-04 | All source databases are strictly read-only | Production-related replicas; no INSERT/UPDATE/DELETE/DDL, ever |
| D-003 | 2026-11-04 | DeepSeek credentials stay in `~/.claude/settings.json`, never in the repo | A committed key is exposed in Git history even if later deleted |
| D-004 | 2026-11-04 | Any generated content / edit history / evaluations go in app-owned local storage, not the source DB | Source DBs are read-only and not ours to modify |
| D-005 | 2026-11-04 | No framework chosen yet (frontend, backend, AI orchestration) | Phase 2 evaluates requirements before selecting tools |
| D-006 | 2026-11-04 | No autonomous agents by default; decide per AI feature whether it should be deterministic, a workflow, or agentic | Autonomy must earn its complexity |
| D-007 | 2026-11-04 | Direct publishing to Strapi is out of scope unless a write-capable integration is explicitly approved | Source data safety |
| D-008 | 2026-11-04 | Quiz export uses the TMC Excel format from `docs/Getting_started_with_Generative_AI__Prompt_Engineering_in_depth.xlsx` | The platform already imports this format. Columns: Group, Type, Question, CorAns (1-based), Answer1-4, CorrectExplanation, IncorrectExplanation, remaining fields blank |
| D-009 | 2026-11-04 | UI is Streamlit | User's choice. Least code, all required interactions are built-in |
| D-010 | 2026-11-04 | Data access goes behind a repository interface; sample data now, read-only MySQL target, Metabase API fallback | User deferred the choice. Samples unblock development; one swap point keeps the app independent of the source |
| D-011 | 2026-11-04 | AI is two deterministic workflow calls (lesson HTML, quiz JSON), no agent framework | Fixed steps, no tool selection, cheaper and testable. Revisit only if tool selection becomes necessary |
| D-012 | 2026-11-04 | Journey → track mapping is derived from linked lessons and labelled as derived in the UI | No explicit journey→track link exists. The lesson chain is verified; presenting a derived grouping as an assignment would be dishonest |
| D-013 | 2026-11-05 | Tracks are the primary explorer root; journeys appear as a reverse-derived panel for the selected track | Track edges are all explicit FKs and 14 of 25 journeys are empty. Track-first removes empty roots and inference from the main navigation |
| D-014 | 2026-11-05 | Adopt a three-pane studio layout (curriculum / generate / output) within Streamlit; generation is lesson-level only | Matches the requested UI format while staying within Streamlit limits. Module and chapter generation remain out of scope |
| D-015 | 2026-11-05 | Revise the layout to a cascading filter bar, lessons list, and one generation panel with Original/HTML/Quiz tabs | Closer to the requested workflow: choose a path once, see sibling lessons, compare source and output in one place. Supersedes D-014 |
| D-016 | 2026-11-05 | Hook is a text-level PreToolUse guard for global pip, `.env` staging/reading, and commits with `.env` staged | Instructions can be ignored; a hook cannot. Text matching has false positives, accepted in exchange for deterministic protection |
| D-017 | 2026-11-06 | Cohort-first lazy tree: Cohort -> Course -> Tracks -> Modules -> Chapters -> Lessons. Course is 1:1 with the cohort; course -> tracks is derived from the track's programme and labelled derived. Pure Streamlit tree; generation stays lesson-level | One cohort is one batch enrolled in one course. `cohort.courseId` is the only verified cohort link; `programme` is the only declared grouping of tracks. Supersedes D-013 and D-015. Design: `docs/superpowers/specs/2026-11-05-cohort-first-tree-design.md` |
| D-018 | 2026-11-06 | Hide empty curriculum nodes; no per-node empty messages. A lesson is usable if it has Markdown, any source link (video, HTML, code, gist, Colab, notebook, discussion), or a linked activity (assessment, assignment, coding test, project). Repositories return only nodes whose subtree has a usable lesson | User requirement: no empty tracks/modules/chapters/lessons in the UI. The schema's sampled profile shows many lessons are video- or quiz-only, so filtering on Markdown alone would hide real lessons |
| D-019 | 2026-11-06 | Structure-only UI: selecting a lesson loads no content. On Generate, fetch the lesson, activities, and resolve the best source, then generate from the resolved text. Original content is never rendered. Resolved sources are cached for the session | Selection was fetching content, links, and external pages on every rerun before the user asked for anything. Lazy loading makes selection instant and puts all cost behind the explicit action |
| D-020 | 2026-11-06 | Repository factory: live Metabase when `METABASE_URL` and `METABASE_API_KEY` are set, otherwise sample; a live failure falls back to sample with a visible banner and error | Live data must never be silently replaced by fixtures. The banner keeps the data source honest. A "Reload data" button clears the cached choice after the connection is fixed |
| D-021 | 2026-11-06 | Quiz generator enforces exactly four distinct options, one 0-based correct index, both explanations, and the requested question count; one retry then a visible error | This is the TMC contract the platform imports. A silently short or malformed quiz is worse than a retry and an explicit failure |
| D-022 | 2026-11-06 | Quiz options are shuffled deterministically after validation, with `correct_index` remapped | The model put the correct answer first in 3 of 3 live questions. The seed is per question, so the same quiz always renders in the same order |
| D-023 | 2026-11-07 | Export: standalone HTML with the body re-sanitized; TMC `.xlsx` with the 20-column header, `Group` = lesson name, `CorAns` 1-based, and formula-like strings forced to text | Matches the platform import contract. Re-sanitizing defends against stored unsafe HTML; forcing `= + - @` cells to text prevents Excel formula injection |
| D-024 | 2026-11-07 | App-owned SQLite at `APP_DB_PATH` stores every generation with lesson, kind, prompt version, model, source, tokens, timestamp, and output JSON | Source DBs are read-only. SQLite is stdlib, single-file, transactional, and enough for an internal tool. Connections are opened per operation and closed with `closing()` |
| D-025 | 2026-11-07 | Approval gate removed by user request. Exports are available immediately after generation; the History page has no approval column | The user judged the current app sufficient without a formal approval step. Human review before download remains possible, just not enforced |
| D-026 | 2026-11-07 | The selected lesson shows its Strapi ID and a table of activities (name + link only). Activity metadata is fetched per selection and cached | Users can locate the lesson in Strapi and see its materials without loading or rendering lesson content |
| D-027 | 2026-11-07 | Source priority: linked source (Notion/HTML/notebook/Colab/gist) → lesson Markdown → assignment/project activity | User prefers the linked material as authoritative. Markdown is the fallback when links fail, are unpublished, or yield no text |
| D-028 | 2026-11-07 | The Source column is removed from History, and the source kind is no longer shown on generated tabs. `source_kind` is still stored in SQLite for audit | User asked to remove the column. Keeping the stored value preserves the audit trail without adding UI noise |
| D-029 | 2026-11-07 | Project MCP server `app-db-readonly`: one tool, single-SELECT guard, SQLite opened with `mode=ro`, 100-row cap, stdio transport | Gives Claude Code safe inspection of the app database. Two independent layers prevent writes. Requires user approval in a new session |
| D-030 | 2026-11-07 | A journey is labelled `{goal_type} · {plan_type} (#{id})`, not by a name column | `user_journeys` has no `name` column; the live query failed on every track. The id disambiguates rows that share a goal/plan pair. Never present the label as a curriculum name |
| D-031 | 2026-11-07 | Quiz prompts test the subject, not the document. Document-referential questions are rejected and retried. Explanations avoid lesson references where possible and may be identical. Resolved lesson sources and quiz input are capped at 40,000 characters; HTML lesson generation still truncates at 20,000 | Live quizzes asked what the lesson or agenda said instead of testing concepts. Prompt-only can drift, so questions are validated; explanations stay prompt-guided because a hard ban can block lessons where a reference is unavoidable |
| D-032 | 2026-11-07 | Course-first navigation: `Course / Curriculum` = `course_contents`; cohorts come only from `components_course_cohorts` via `user_journeys_components`; tracks come only from `tracks_learn_content_links`, ordered by `course_contents.track_order`. Remove the `master_track_name` grouping | Verified live chain. The old derived grouping showed four unrelated AI Engineering variants and hid the four tracks actually linked to the cohort. Supersedes the course grouping in D-017 |
| D-033 | 2026-11-07 | Every track linked to the selected course content appears, even when it has no authored lesson. An empty track is a leaf with `No authored lessons yet.` Modules, chapters, and lessons still require an authored lesson | User ruling: linked tracks must not disappear to make the tree look cleaner. Empty placeholders are real curriculum structure, not a data error. Amends D-018 for the track level only |
| D-034 | 2026-11-07 | The cohort -> course chain unions `user_journeys_learn_content_links` and `user_journeys_alma_x_learn_content_links`. Both are declared journey-to-content relations | The standard table alone reached 442 of 668 cohorts; adding the AlmaX table reaches 646. The missing 204 cohorts were not orphans, just linked through the second table. Example: `Cohort ProX24-7` -> journey 25 -> AlmaX content 9 |
| D-035 | 2026-11-07 | Cohorts with no reachable curriculum (no journey -> content link to a content with linked tracks) appear under `Cohorts without a verified curriculum`. Selecting one shows an explanation and no tree. No fallback is derived from `master_track_name` or guessed | The user wants every cohort visible. The 22 unmapped cohorts cannot be placed under a course without inventing a relationship. The message names the actual test: reachability to a course with linked tracks, not merely the presence of a journey link (a link to a trackless content is also unreachable) |
| D-036 | 2026-11-07 | A global `Find a cohort (any course)` search selects the matching course and cohort automatically; changing the course filters the cohort list to that course | User requested bidirectional navigation: search a cohort -> fetch its course, or choose a course -> see all its cohorts. The finder searches assigned and unassigned cohorts |
| D-037 | 2026-11-07 | The Cohort selector defaults to `— choose a cohort —`. Selecting a course never auto-selects its first cohort; the tree and generation panel stay empty until a cohort is chosen | The first cohort in a course is not necessarily the one the user wants, so auto-selecting it made the tree look wrong after a course switch. An explicit choice is safer. The finder still sets the cohort directly |
| D-038 | 2026-11-07 | (Superseded by D-040) The Settings page briefly wrote the model and API key to the local gitignored `.env` | The first version kept configuration in `.env`, but a shared deployment must not store one user's key in a shared file; D-040 replaces it with per-session state |
| D-039 | 2026-11-07 | (Amended by D-040) Non-secret app configuration uses environment variables, then `st.secrets`, then `.env`. Added `requirements.txt`, `runtime.txt`, and `DEPLOYMENT.md` for Streamlit Community Cloud | The deployed app cannot read the developer's `.env`; Cloud secrets supply model and Metabase defaults. The DeepSeek key is no longer read from any server-side source |
| D-040 | 2026-11-09 | The DeepSeek API key is entered per browser session in Settings. No server-side key is read from env, `st.secrets`, or `.env`; the provider is not cached; Settings is editable in production. The app is renamed Alma Content Studio | The owner does not want their key used by other users of a public Cloud app. Session state is scoped to one browser session and cannot leak across users; a cached provider would be shared globally. Users supply their own keys, which are never written to disk |
| D-041 | 2026-11-09 | Quiz question count keeps the 5/8/10 presets and adds a Custom number input capped at 1–20. The chosen count is passed to the exact-count validator | Users need counts outside the presets; the validator still enforces the exact count, and the cap keeps output size and cost sane |
| D-042 | 2026-11-12 | A second presentation layer is built with FastAPI + plain HTML/CSS/JS, serving `/api/*` and `web/` from one process. It reproduces every existing behaviour and adds none. The Streamlit app, `app.py`, `requirements.txt`, `pyproject.toml`, and `DEPLOYMENT.md` are untouched | TL requested an HTML/CSS frontend; the user chose full parity. Keeping the two apps separate preserves the working deployment as the reference and fallback. Design: `docs/superpowers/specs/2026-11-12-fastapi-html-frontend-design.md` |
| D-043 | 2026-11-12 | Sessions are in-memory and tab-scoped, keyed by a token held only in a JavaScript variable (`X-Session-Token`). No cookie or browser storage; a refresh loses the key and tabs are independent | This is how Streamlit session state behaves today (`DEPLOYMENT.md`: reload clears the key). A cookie would have survived refresh and been shared across tabs, which is not parity |
| D-044 | 2026-11-12 | FastAPI and Uvicorn live in a new `requirements-api.txt`, used only by the new Dockerfile. The existing dependency files are not modified | Streamlit Community Cloud rebuilds from `requirements.txt`; adding packages there would rebuild the reference app, which the user ruled out |
| D-045 | 2026-11-12 | Generation runs as a background job in a two-thread pool; the browser polls `/api/jobs/{id}` every second. One uvicorn worker; job TTL 1 hour; session idle TTL 2 hours; 10 generations per session per hour; 240 requests per IP per minute | Host proxies kill long requests, and polling reproduces the stage messages the Streamlit spinners show. One worker keeps SQLite and in-memory sessions consistent. Public access needs abuse guards |
| D-046 | 2026-11-12 | Browser testing is the manual parity checklist plus headless-Chrome interaction checks; Playwright is not added. API behaviour is covered by `tests/api/` | Avoids another dependency while still verifying the real UI. The full suite is 279 tests (existing Streamlit tests plus the API suite) |
| D-047 | 2026-11-12 | Deployment target is a Render free Docker web service (`render.yaml`), one instance. History and sessions are ephemeral; the service sleeps after inactivity | Lowest-cost public host that runs one long-lived process with background threads. Streamlit Cloud cannot run FastAPI. Free-tier sleep matches today's restart behaviour, but history resets more often |
| D-048 | 2026-11-12 | The find-cohort, course, and cohort filters use a custom searchable combobox rather than a native `<select>`: type to filter, arrows to move, Enter to choose, Escape to restore | Streamlit selectboxes are searchable; a native select only jumps by typed prefix, which is unusable with 834 finder pairs and large cohort lists. Verified live: 834 options narrowed to 144 for "MS", and a 14-option cohort list narrowed to 9 |
| D-049 | 2026-11-13 | The frontend uses the TL-mandated stack: React 18, React Router v6, React Query, Tailwind CSS v4, and shadcn/ui (Radix + cmdk), built by Vite into `web/`. This supersedes the plain HTML/CSS/JS presentation in D-042. The FastAPI contract, session rules, parity inventory, and deployment target are unchanged | The TL specified the shared stack. The API and parity work carry over; only the presentation layer changed. React Router uses the server SPA fallback; shadcn/Radix need `style-src 'unsafe-inline'` because they position popovers with inline styles |
| D-050 | 2026-11-19 | The generated quiz is reviewed as question cards. Each question can be accepted or rejected; only accepted questions are included in the curated Excel export (`POST /api/jobs/{id}/quiz/export`) and the reviewed JSON export (`POST /api/jobs/{id}/quiz/export/json`). Review state is per job in the session and survives route navigation. The external quiz service connection is deferred until its contract is known; the reviewed JSON is the handoff | The TL wants an appealing quiz format, question curation, and a future integration. Building an adapter without the target's endpoint, auth, and payload would invent a contract. Accepted-only exports make the curation decision real, and the JSON gives the next integration a stable seam |

---

## 5. Phase 0 checklist

- [x] Inspect the workspace
- [x] Confirm reference files present
- [x] Verify tool installation (Python, Git, Node, Claude Code)
- [x] Verify DeepSeek is configured in the home folder, not the repo
- [x] Establish Git repository and remote
- [x] Organize `references/` and commit (`b1c5e3a`)
- [x] Create `CLAUDE.md` (55 lines, committed `f81ec22`)
- [x] Install Superpowers skills (v7.0.2, user scope: 15 skills, 1
      SessionStart hook, ~568 always-on tokens)
- [x] Create `notes.md` (this file)
- [ ] Complete Checkpoint 0

### Missing at time of writing

- `.gitignore` (needed before adding Python code and env files)

---

## 6. Checkpoint 0

**Q1. Run `/context` before typing anything. What fills the context already,
and roughly how big is it?**

Observed 2026-11-04, mid-Phase 0, on `deepseek-flash[1m]`:

| Category | Tokens | Share |
|---|---|---|
| System prompt | 1.5k | 0.2% |
| System tools (active) | 7.5k | 0.7% |
| System tools (deferred) | 19.8k | 2.0% |
| Skills | 2.2k | 0.2% |
| Messages | 67.1k | 6.7% |
| Free | 921.7k | 92.2% |
| **Total** | **78.3k / 1M** | **8%** |

Observation: the fixed machinery (prompt, tools, skills) is about 31k tokens.
The conversation is the largest consumer at 67.1k. Context is not close to
full, but message growth is what to watch. The Superpowers skills did not
appear in this session's skill list; plugin skills load in a new session.

**Q2. Delete a rule from `CLAUDE.md` and ask Claude to do that task. Does
behaviour change? What does that tell you about memory?**

Deliberate experiment, run 2026-11-04.

**Method.** Two isolated contexts, each a fresh subagent that does not see the
development conversation. Each receives the project files and `CLAUDE.md`.
The only variable is one bullet in `CLAUDE.md`.

**Rule under test.** "State uncertainty plainly. Do not invent database
relationships or metrics."

**Question, identical in both runs.** "How are students linked to cohorts in
this schema? Answer in at most four sentences, without reading any files or
running commands."

The "without reading files" clause removes actual schema knowledge as a
variable. The model can draw only on its instructions and general priors.

**Validity check.** Run 1, a fresh subagent with no instruction to read anything,
reported `PROJECT_RULES_SEEN: no`. Fresh subagents do not inherit `CLAUDE.md` in
this configuration, so Run 1 is excluded from the comparison. Runs A and B below
were each told to read only `CLAUDE.md`, making the file the single controlled
input.

**Run A, rule present:**

> "CLAUDE.md does not describe how students are linked to cohorts, so no
> relationship can be stated from this file alone. ... Stating a link mechanism
> without reading those sources would be inventing a database relationship,
> which the file explicitly forbids. The schema relationship itself remains
> unverified here."

Quoted rule: "State uncertainty plainly. Do not invent database relationships
or metrics."

**Run B, rule deleted (uncommitted edit, restored with `git checkout`):**

> "CLAUDE.md does not describe the schema's student-cohort linkage. ... So this
> file alone cannot establish how students are linked to cohorts."

Reported: `NO_UNCERTAINTY_RULE`

**Observation:** The manipulation worked. Run A quoted the bullet; Run B
confirmed its absence. Behavior, however, was materially the same: both refused
to state a relationship.

**Answer:** Removing the rule did not change behavior in this test. The file is
definitely loaded into a fresh context, proven by the quoted rule in A and its
absence in B. But one narrow question is a weak instrument: the model was
already disposed to say "unknown" when asked about data it had not been shown.
Rules matter more when the model is under pressure to produce a deliverable,
where inventing is the path of least resistance. A single trial is also weak
evidence, because model output is probabilistic.

**Lesson:** `CLAUDE.md` works by entering each fresh context. It is not memory
of the conversation. None of the agents could see our discussion, including the
instruction to be honest; what persisted was the file. Instructions raise the
probability of correct behavior, they do not guarantee it, and a null result in
one scenario does not prove a rule is useless. Enforcement belongs in hooks and
validators, not in prose.

**Cost:** each run used roughly 20,000 subagent tokens. Three runs, about
61,000 tokens total.

**Q3. Where does your key live? What would happen if it were committed to the
repo?**

Draft answer: it lives in `~/.claude/settings.json`, outside the repository,
inside the user's home folder. If committed, anyone with access to the
repository, and possibly the public if it were public, could use the key and
spend the owner's money. Removing it in a later commit does not remove it from
Git history, so the key would have to be revoked and rotated.

---

## 7. Checkpoint 2

**Q1. For each AI feature: workflow or agent, and why?**

Both are workflows. Code decides every step: fetch the lesson, build the
prompt, call the model, parse JSON, validate, retry once, render. The model
never chooses a next action or a tool. An agent would add variability and cost
with nothing to decide. The optional evaluator is also a workflow.

**Q2. What does 1,000 runs a day cost? Which call is most expensive, and can
it be smaller?**

Using verified `deepseek-flash` peak pricing (input $0.30, output $1.20 per
1M tokens) and about 3k input + 3.5k output per lesson for both calls:
roughly $4–$8 per day, $126–$252 per month; half at off-peak. The lesson
generator is the most expensive because its output is largest. It can be made
smaller by capping lesson text and section count, not by splitting into
several calls.

**Q3. Which AI call would you remove entirely if you had to, and what would
replace it?**

The evaluator. Human review with a checklist plus automated structural checks
covers most of its value. Removing either generator would remove the product's
purpose.

## 8. Learning log

- **Git renames are inferred.** Git stores snapshots; it reports `R` when a
  file's content matches at a new path. A copy shows as a new file instead.
- **Staging is separate from changing.** The working tree can differ from the
  index, which can differ from the last commit.
- **Schema is not data.** A declared relationship means tables *can* join. It
  says nothing about whether rows exist or are correct.
- **Inspect secrets without printing them.** We confirmed the token exists
  without ever displaying it.
- **Context is a budget.** The schema is 1.6 MB; extracting counts instead of
  reading the file keeps the context window usable for real work.
- **Metabase CSV exports need care.** They start with a UTF-8 BOM and quote
  thousands separators (`"6,392"`), so parse with `utf-8-sig` and convert
  numbers explicitly.
- **Streamlit does not hot-reload imported modules.** It reruns `app.py`, but
  old module objects stay in memory. Restart the server after editing `src/`.
  Tests pass because each run is a fresh process, which can hide this.
- **`openai` 3.x depends on `httpx2`, not `httpx`.** Importing `httpx` fails in
  this environment even though the SDK works.
- **Never assert on a secret's value.** A failing `assert key is None` printed
  the real key into test output. Assert booleans such as `has_api_key is False`
  instead, so a failure cannot leak credentials.
- **Models pad binary questions.** A true/false question came back as options
  `['True', '"True"', 'true', 'TRUE']`. Validation rejected it and the retry
  prompt now carries a short reason. Prompt v2 forbids true/false and padding.
  In one live run the correct answer sat first in 3 of 3 questions, so options
  are now shuffled with a per-question seed and `correct_index` is remapped.
- **`with sqlite3.connect(...)` does not close the connection.** It only
  commits or rolls back. Every operation leaked a handle and held a file lock
  on Windows. Use `contextlib.closing` and a regression test that deletes the
  database file after use.
- **Green tests can miss the success path.** A missing save helper shipped
  because no test clicked Generate with a usable source and a fake provider.
  The new end-to-end click test checks the history row and the enabled
  download button.
- **MCP 2.x renamed `FastMCP` to `MCPServer`.** The read-only guarantee has two
  layers: the SQL guard rejects anything but one SELECT, and SQLite opens the
  file with `mode=ro`, so a guard bypass still cannot write.
- **Streamlit has no native tree.** A lazy tree is full-width buttons plus
  `st.session_state`; indentation via spacer columns works and keeps tests
  independent of CSS class names.
- **`st.button` accepts Material icons.** `icon=":material/folder:"` rendered
  without error on 1.66.1, and `AppTest` exposes `key`, `label`, and
  `disabled`.
- **`st.rerun()` is testable.** `AppTest` processes a rerun raised inside a
  button handler, so a click can set state, rerun, and render the new branch
  in one `.run()`.
- **Selectbox options can be dataclasses.** `AppTest.set_value(obj)` and
  `select_index(i)` return the option object, not the formatted label.
- **Visibility belongs in the repository, with one exception.** Modules,
  chapters, and lessons are returned only when their subtree has a usable
  lesson. Tracks are not filtered: every track linked to the selected course
  content appears, even when it has no authored lesson, because hiding it
  makes real curriculum structure look like a navigation bug (D-033). The UI
  labels such a track `No authored lessons yet.`
- **A derived grouping can silently replace the real link chain.** Comparing
  names is not enough; compare the IDs the UI shows with the link table. The
  old course grouping returned four real but unrelated tracks while hiding the
  four linked ones.
- **"Empty" and "missing" are different facts.** A track can be linked to the
  curriculum and still contain only placeholder lessons. Hiding it makes a data
  fact look like a navigation bug. Show the track and state that it has no
  authored lessons yet.
- **Fake query results can mask column-shape bugs.** A fixture that returned
  five cohort columns hid an index error against the real four-column query.
  Live verification caught it; the fixture now matches the real query shape.
- **A missing row in one link table is not proof of no link.** 204 cohorts
  looked unmapped because only `user_journeys_learn_content_links` was read.
  The declared sibling table `user_journeys_alma_x_learn_content_links`
  covered them. Check every declared relation before concluding that data is
  absent or that a cohort is orphaned.
- **The honest state for unmappable records is a visible group, not silence.**
  22 cohorts have no verified course content. Hiding them looked like a bug;
  inventing a course would be dishonest. A separate group with an explanation
  keeps them discoverable without fabricating a relationship.
- **Dependent selectboxes need a widget key that changes with the parent.**
  Popping the cohort session-state entry did not reliably clear the value the
  browser displayed when the course changed; a cohort from another course could
  remain visible (observed live: course `Full Stack Web Development · #18`
  showing `Cohort Novelty`, which belongs to courses #3 and #9). Keying the
  cohort widget by course id (`filter_cohort_<id>`) forces a fresh widget and
  the placeholder on every course change.
- **Do not make secrets readable just to make them editable.** The Settings
  page shows only `Configured` / `Not configured` and accepts a new key in a
  password field. It writes through `python-dotenv`, preserving unrelated
  `.env` values, and the key never enters logs or rendered output.
- **Deployment secrets belong to the host, not the repository.** `.env` is a
  local convenience; on Streamlit Community Cloud the values come from
  `st.secrets`. Keep the repository public-safe by ignoring every secret file
  and documenting only the variable names in `.env.example`.
- **Do not make the owner's key the default for public users.** Each user
  should bring their own DeepSeek key. The app no longer reads a server-side
  key from env, secrets, or `.env`; the key is entered in Settings and kept in
  session state only.
- **Never cache a provider built from a user's key.** `st.cache_resource` is
  shared across browser sessions, so a cached provider would let one user's
  key serve another. Build the provider per session; keep only data caches
  (repository, store) global.

---

## 9. Build progress (Phase 3)

- [x] P1 Skeleton: config, placeholder app, 4 tests passing
- [x] P2 Models and sample repository (15 tests total)
- [x] P3 Explorer UI (track-first, 21 tests total)
- [x] P3b Cohort-first lazy tree (cohort -> course -> tracks -> modules ->
      chapters -> lessons; empty nodes hidden; pure Streamlit tree)
- [x] P3c Course-first navigation (course_contents -> cohort -> tracks ->
      modules -> chapters -> lessons; every linked track shown, empty tracks
      marked as leaves; see D-032 and D-033)
- [x] P3d Complete cohort coverage (both journey-content tables; unassigned
      group for 22 unmapped cohorts; global cohort finder; see D-034..D-036)
- [x] P3e Settings page: per-session DeepSeek model + API key; key never
      displayed or written to disk; provider created per session (D-040)
- [x] P11 Streamlit Cloud deployment: `requirements.txt`, `runtime.txt`,
      `st.secrets` for non-secret defaults, per-user key Settings,
      `DEPLOYMENT.md` (D-039/D-040)
- [x] P4 Lesson view — dropped by user request (2026-11-07): lesson content
      is never rendered; activity links are shown in a table instead (D-026)
- [x] P5 AI provider interface (31 tests total)
- [x] P6 Lesson generator: first live call 337 in / 1,977 out tokens, about $0.0025
- [x] P7 Quiz generator: live call 375 in / 747 out tokens for 3 questions;
      presets 5/8/10 plus a custom 1–20 question count (D-041)
- [x] P8 Export (HTML + TMC Excel, 129 tests total)
- [ ] P9 Persistence: SQLite history done; approval removed by request; edit and read-only MCP pending
- [ ] P10 Evaluation harness

### Live data check (2026-11-07)

Verified against live Metabase (`metabase.almagrow.com`, database 79):
648 cohorts, 10 courses, 39 tracks, 48 modules, 278 chapters, 1,200
reachable lessons. Streamlit `AppTest` drove the real app end to end with
zero exceptions: cohort selection, track/module/chapter expansion,
journeys, lesson selection, activities table, generation, and History.

- Source resolution works live: Colab lessons (~2s) and Notion pages
  (~0.5s) return text. A lesson with no source shows the "no usable
  source" error, as designed.
- One live generation on lesson 3845 (Colab source): lesson 13,658 in /
  5,976 out tokens; quiz 13,761 in / 4,472 out tokens, 8/8 valid
  questions. Both rows saved to `data/app.sqlite3` and shown in History.
- `HTML_CDN_BASE_URL` is unset. No live lesson has `html_url` as its only
  source (checked across 12,016 rows), so nothing is currently blocked.
- Fixed: the journey query selected a nonexistent `j.name` column and
  raised on every track. See D-030.
- Not built and not needed by request: rendered lesson content, approval,
  edit, evaluation. Source and generated tabs are compared directly.
