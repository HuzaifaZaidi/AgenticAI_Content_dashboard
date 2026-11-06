# Design — Live Metabase curriculum and lesson activities

Date: 2026-11-06. Status: approved 2026-11-06.

Extends: `2026-11-05-cohort-first-tree-design.md` (D-017, D-018).
The cohort-first tree is merged to `main` (PR #1) and runs on the synthetic
sample. This design replaces the sample with live, read-only Metabase data and
adds the lesson activities panel.

## 1. Intent

The program team needs the real curriculum, not the fixture. Metabase is now
available read-only. The live data also corrects two assumptions:

- `programme` is a plan/entitlement (Masters links all 84 tracks), not the
  course grouping. The live course grouping is `master_track_name`.
- The live tables are smaller than the schema snapshot: 12,016 lessons, 2,568
  chapters, 668 cohorts, not 16,973 / 2,615 / 638.

Each lesson should show the activities it actually has — reading, video, HTML,
code/notebook, quiz, assignment, coding test, project, peer review — with no
empty rows. The app should still hide empty tree nodes per D-018.

## 2. Goals

1. A read-only `MetabaseCurriculumRepository` implementing the existing
   `CurriculumRepository` protocol.
2. Course = `master_track_name`: the cohort's course variant resolves to its
   master, and the tracks are the visible variants in that master group.
3. Track labels distinguish variants: `name · track_type · #id`.
4. Live D-018 hiding: a node appears only when its subtree has a usable lesson
   linked to a chapter. A lesson is usable with Markdown, any source link, or
   any linked activity.
5. Counts reflect only curriculum reachable from a visible cohort.
6. A lesson activities panel that lists only present activities, with titles,
   types, URLs, and quiz question counts.
7. A cached snapshot plus lazy per-chapter lesson loading, with a Refresh
   control. Live data with a clear sample fallback when Metabase is not
   configured.
8. No new dependency; no secret in a log; no student table queried.
9. Preserve the derived journeys caption with curriculum-only data.
10. Order modules, chapters, and lessons by the curriculum order fields, with
    a name/id fallback.
11. Resolve lesson content from the stored sources in this order: Markdown,
    Colab notebook, Gist, Notion page, HTML export. Use the resolved text as
    the generator source via a new `lesson_v2` prompt. Video-only and
    quiz-only lessons stay disabled with an explanation.

## 3. Non-goals

- Student, enrollment, progress, coach, or PII data.
- Writing to Metabase or Strapi.
- Real-time freshness. A manual refresh is enough.
- Global search across lessons.
- Generating content for material-only lessons (disabled with an explanation).
- Quiz generation (P7).
- Cohort filtering beyond the searchable selectbox (a follow-up).
- Editing activities.
- Video/audio transcription. No transcript field exists; video-only lessons
  remain non-generatable.
- Fetching arbitrary URLs. Only the configured CDN base plus the lesson's
  `html_url` filename.

## 4. Anti-goals

- Rendering empty cohorts, courses, tracks, modules, chapters, or lessons.
- Rendering empty activity rows such as "No video".
- Advertising courses/tracks the cohort selector cannot reach.
- Silently truncating data at Metabase's 2,000-row response limit.
- Printing the API key, or querying student/progress tables.
- Treating `programme` as the course grouping.
- Crashing the page on a Metabase error or timeout.
- Generating from an unresolved or empty source, or fetching outside the
  configured CDN base.

## 5. Constraints

- Source data is read-only. Only `SELECT`.
- Metabase API via `POST /api/dataset` with `X-API-KEY`. The key lives in
  `.env`; it is never printed, logged, or committed.
- No new dependency: use the standard library `urllib.request`.
- The Metabase user is non-superuser with read access to `ab-RDS-rr` (db 2)
  and `RDS-RR-Strapi` (db 79).
- Metabase responses return HTTP 200/202 with `data.rows`. A non-aggregate
  response is capped at 2,000 rows by default; the design keeps each query
  below that or paginates.
- Cross-database joins are not available in one Metabase query. Cohort
  (db 2) and curriculum (db 79) rows are joined in Python. Quiz question
  payloads (db 2) are fetched separately from their assessment ids (db 79).
- Streamlit reruns the script; the snapshot and per-level caches live on the
  repository object held by `st.cache_resource`.
- The sample repository remains for tests and as the unconfigured default.
- HTML generation requires `HTML_CDN_BASE_URL`. If it is unset, HTML-source
  generation is disabled with a clear message; the rest of the app works.
- The HTML fetch uses stdlib `urllib`; text extraction uses `html.parser`; the
  text is capped at `MAX_CONTENT_CHARS`. The prompt moves to `lesson_v2`;
  `lesson_v1` stays for history.

## 6. Verified live facts (2026-11-06)

| Item | Live | Schema snapshot |
|---|---:|---:|
| Cohorts | 668 (648 with `courseId`, 20 null) | 638 |
| Distinct cohort course variants | 15 | — |
| Reachable master courses | 10 | — |
| Tracks (all / reachable) | 84 / 39 | 84 |
| Modules (all / reachable) | 266 / 48 | 266 |
| Chapters (all / visible / reachable) | 2,568 / 594 / 278 | 2,615 |
| Lessons | 12,016 | 16,973 |
| Usable lessons (source or activity) | 6,588 | — |
| Usable and chapter-linked | 6,333 | — |
| Lesson–chapter links | 9,333 (1:1 lesson→chapter) | 8,742 |
| Chapter–module links | 1,161 (1,161 chapters / 239 modules) | 1,133 |
| Module–track links | 275 (102 modules / 80 tracks) | 275 |

Lesson sources: content 2,006; HTML 4,410; video 1,091; CDN video 972; gist
785; Colab 783; discussion 148; code 2; notebook 17.

Usable-linked chapter ids: 1,617; 1,161 chapters have a module link; the
intersection (visible tree chapters) is 594.

URL formats: `html_url` (4,410) and `code_url` (2) are bare filenames/paths;
`video_url` is mostly a bare path (81 of 1,091 start with http);
`cdn_video_url`, `gist_url`, `colab_url`, `discussion_url`, and
`notebook_lm_link` are full URLs.

Ordering columns (`tracks.module_order`, `course_modules.chapter_order`,
`learn_chapters.lesson_order`) are newline-separated slug lists, not ids.

HTML generation: 4,410 lessons have an `html_url` bare filename; the CDN base
is not in the data. The video CDN host is `media.almagrow.com`; the HTML base
path is unknown and must be configured.

Source access (verified 2026-11-06): the Colab Drive download and the raw
Gist return the notebook JSON (the sample: 72/71 Markdown cells, 53 code
cells, ~4.1 MB of cell text). The public Notion `loadPageChunk` API returns
the page block map without a token (the sample: 112 blocks, 15,614 chars).
A non-public Notion page would need an integration token; none is available.
`notion_id` is a source column (59% null in the schema profile) and was
missing from the D-018 usable rule, so Notion-only lessons were hidden.

Activity links: assessments 1,542 lessons; assignments 689; coding 536;
projects 15; peer review 100.

Assessments: 1,761 (quiz 1,190; competency 506; null 65). `assessment_details`
991 rows; 990 overlap the 1,615 Brillium config ids. `questionData` is
double-encoded JSON; the sample assessment has 30 questions, each with `Type`,
`Points`, `Text`, `CorrectExplanation`, `IncorrectExplanation`, and four
`Answers`.

`programme` is a plan: Masters 84 tracks, Iconic IITG 22, IITP 37, Premium 30,
Free 20. `master_track_name` is the course grouping: 25 groups, 2–9 tracks
each, 3 null. The 15 cohort variants map to 10 reachable masters:
AI Engineering, Applied Thesis Project, Data Analytics & Business Intelligence,
Data Science & Agentic AI, ML Engineering, Masters in CS: DS (Specialisation),
Masters in CS: SE (Foundation), Masters in CS: SE (Industry Immersion),
Masters in CS: SE (Specialisation), UG Diploma in Computer Science.

## 7. Approaches considered

### 7.1 Data access

| Option | Verdict |
|---|---|
| Metabase API repository | Chosen by the user. Read-only, no DB credentials, works today. |
| Direct MySQL | Rejected: no read-only database user/host configured. |
| Sample only | Rejected: the user wants the real curriculum. |

### 7.2 Visibility and loading

| Option | Verdict |
|---|---|
| Upper-level snapshot + lazy per-chapter lessons | Chosen. Every query stays under the 2,000-row cap; the tree is fast after one load; counts are exact. |
| Full snapshot of every lesson/link | Rejected: 9,333–12,016-row responses hit the cap and are heavy. |
| Lazy `EXISTS` at every level | Rejected: many round trips, slow clicks, and the cohort visibility query is deep anyway. |

### 7.3 Track variants

The live master group has 2–9 variants, often with the same name. The user
chose **label every variant**: `name · track_type · #id` (for example
`Applied Thesis Project · industry · #74`). One-track-per-master and
master-groups-as-tracks were rejected because they hide curricula or need an
undeclared parent.

### 7.4 Activities

The user chose **full present list with quiz counts**: source links plus
linked activities, titles/types/URLs, and quiz question counts. Sources-only
and types-only were rejected as less useful.

### 7.5 Failure mode

Live when configured; the sample remains the unconfigured default. If the
Metabase snapshot fails, the page shows the error and a Retry; it does not
silently present sample data as live.

### 7.6 Generation source for non-Markdown lessons

| Option | Verdict |
|---|---|
| Markdown only | Rejected by the user: only 2,006 of 12,016 lessons |
| Stored sources: Colab, Gist, Notion, HTML | Chosen by the user; the public sources are verified; Notion/Colab/Gist need no token |
| Activity text | Fallback for lessons with only activity text |
| Video transcripts | No transcript field; out of scope |

## 8. Architecture

```
Streamlit app
  get_repository()
    METABASE_URL + METABASE_API_KEY set -> MetabaseCurriculumRepository
    otherwise                          -> SampleCurriculumRepository
        |
        +-- MetabaseClient       stdlib urllib, X-API-KEY, 200/202, timeouts
        +-- snapshot             cohorts, tracks, modules, module-track,
        |                        chapter-module, visible chapters, names,
        |                        reachable lesson count
        +-- lazy loaders         lessons per chapter, lesson content,
        |                        lesson activities (cached)
        +-- ordering             module/chapter/lesson slug order lists
        +-- journeys             derived curriculum journeys (no student data)
        +-- source resolver      Markdown, Colab, Gist, Notion, HTML
        +-- source extractors    notebook cells, Notion blocks, HTML text
        |
  ExplorerService (unchanged)
  TreeLoader (unchanged)
  ui/curriculum.py (track labels, activities panel, refresh/error)
```

- `Settings` gains `metabase_url`, `metabase_api_key`, and `has_metabase`.
  `.env.example` gets placeholders with empty values.
- `Track` gains `track_type: str = ""`. `LessonActivity` is added.
- `CurriculumRepository` gains `list_lesson_activities(lesson_id)`.
- The sample repository implements the new method and track types so the
  contract and UI tests cover both implementations.

## 9. Data mapping

### 9.1 Cohorts and courses

- db 2: `SELECT cohortId, name, courseId, courseType, startDate FROM cohort
  WHERE courseId IS NOT NULL`.
- A cohort is visible when its `courseId` track's `master_track_name` is in
  the reachable master set (a master with at least one visible track).
- `Course.id` = the cohort's variant track id; `Course.name` =
  `master_track_name`. Two cohorts whose variants share a master get the same
  course name and track list.
- `list_tracks(course_id)` resolves the master and returns the visible
  variants with that master, sorted by label.
- Track label: `"{name} · {track_type} · #{id}"`; if `track_type` is empty,
  `"{name} · #{id}"`. The generation prompt and breadcrumb keep the base
  `name`; only the tree button uses the label.
- The 3 tracks with a null `master_track_name` (16–18, "Almax … Track") are
  not any cohort's course variant, so they are excluded from live courses. If
  a future cohort references a null-master track, fall back to the track name
  as the course.

### 9.2 Visible tree

- Usable lesson ids: the union of lessons with a source column (`content`,
  `video_url`, `cdn_video_url`, `html_url`, `colab_url`, `gist_url`,
  `notion_id`, `code_url`, `notebook_lm_link`, `discussion_url`) and lessons
  present in any of the five activity link tables.
- Visible lessons: usable lessons that appear in
  `course_lessons_learn_chapter_links` (1:1 in live data).
- Visible chapters: the usable-linked chapter ids (1,617) intersected with
  the chapters that have a module link (1,161) → 594 visible chapters.
- Visible modules: the modules of visible chapters.
- Visible tracks: the tracks of visible modules.
- Reachable masters: the masters of the tracks reachable from the visible
  cohorts' course variants.
- Counts: cohorts (visible), courses (reachable masters), tracks, modules,
  chapters (visible), lessons (an aggregate count scoped to the reachable
  masters). No count includes an unreachable master.
- Every snapshot query returns fewer than 2,000 rows:
  cohorts 648; tracks 84; modules 266; module–track 275; chapter–module 1,161;
  usable-linked chapter ids 1,617; chapter names 594; lesson count one row.
- `list_lessons(chapter_id)` runs one per-chapter query with the material
  condition; a chapter has a handful of lessons. Results are cached.

### 9.3 Ordering

`tracks.module_order`, `course_modules.chapter_order`, and
`learn_chapters.lesson_order` are newline-separated slug lists. The live
repository fetches the slugs and orders modules, chapters, and lessons by the
list index; an item missing from the list (or a null list) falls back to name
then id. The sample repository keeps its position order. The domain models do
not need a slug field; ordering stays in the adapter.

### 9.4 Lesson activities

For a selected lesson, one db 79 query returns the source columns and
`EXISTS` flags for the five activity link tables. Parent titles/types are
fetched by joins on the link tables:

- Reading: non-empty `content`; detail "Markdown".
- Video: `video_url` or `cdn_video_url`; one row, preferred URL.
- HTML: `html_url`.
- Code / Gist / Colab / Notebook: the corresponding column, one row each.
- Discussion: `discussion_url`.
- Quiz / Competency: `learn_assessments.title`, `assessment_type`,
  `time_in_min`.
- Assignment: `learn_assignments.name`.
- Coding test: `coding_assessments.title`; problem count when cheap.
- Project: `learn_projects.name`.
- Peer review: the peer-review link to `learn_assessments`.

URL rendering: `LessonActivity.url` keeps the raw value. The UI renders a
link only when it starts with `http://` or `https://`; otherwise it shows the
value as text. `html_url` and `code_url` are bare filenames/paths, so they are
text, not broken links; no CDN base is known. Video prefers `cdn_video_url`
(972 full URLs); if absent, a bare `video_url` is shown as text. `gist_url`,
`colab_url`, `discussion_url`, and `notebook_lm_link` are full URLs.

Quiz question counts: for each assessment, join
`learn_assessments_components` (`component_type = 'course.brillium-config'`)
to `components_course_brillium_configs.assessment_id`, then query db 2
`assessment_details.assessmentId`; parse the double-encoded `questionData`
JSON twice and count the array. If no details row exists, omit the count
(990/991 coverage). Counts are fetched per selected lesson and cached;
competency assessments without a details row omit the count. No
snapshot-time precompute.

`LessonActivity(kind, title, url="", detail="")`. Only present activities are
returned; the UI renders no placeholder rows. The activities table shows:

| Activity | Details | Link |
|---|---|---|
| Reading | Markdown | — |
| Video | CDN video / bare path | full URL if `http(s)`, else — |
| HTML | filename | URL only with a configured CDN base, else — |
| Gist / Colab / Notebook / Discussion | type | full URL |
| Notion | page | `notion.so/<id>`; "not published" if the block map is empty |
| Quiz / Competency | title · type · time · question count | — (no external URL in the data) |
| Assignment | name | `assignment_link` if it is a full URL |
| Coding test | title · problem count | — |
| Project / Peer review | name/title | — |

### 9.5 Counts

The header shows the reachable counts. The live count of reachable lessons is
computed with one aggregate query scoped to the reachable master/track ids;
the other counts come from the snapshot. The spike's all-visible numbers
(22 courses, 72 tracks, 125 modules, 594 chapters, 6,333 lessons) are not the
navigable totals.

### 9.6 Journeys (derived)

The merged journeys caption is preserved. `user_journeys` is a Strapi
curriculum content table (25 journeys) linked to lessons; it carries no
student/progress data. For an expanded track, one query joins the journey
lesson links through the lesson→chapter→module→track chain, filtered to the
track's visible lessons. The result is labelled "derived from lesson links".
No `Users`, progress, subscription, or other student table is queried.

### 9.7 Generation source for lesson content

- `LessonSource(kind, url)`: the live `get_lesson` includes the content and
  source rows (`content`, `colab_url`, `gist_url`, `notion_id`, `html_url`,
  `notebook_lm_link`); the sample can include one.
- `LessonSourceResolver`: Markdown content first; else a Colab notebook
  (`colab_url` → Drive id → `drive.google.com/uc?export=download&id=<id>` →
  `.ipynb`); else a Gist (`gist_url` → raw gist → notebook or text); else a
  Notion page (`notion_id` → hyphenated page id → `loadPageChunk` → block
  map); else an HTML page (`html_url` + `HTML_CDN_BASE_URL`); else activity
  text; else None.
- Notebook extraction: the cells; Markdown as text, code fenced; strip Colab
  badges/outputs; cap at `MAX_CONTENT_CHARS`.
- Notion extraction: the page `content` block ids in order; each block's
  `properties.title` rich text; headings, lists, code, quotes; follow
  children; paginate the `loadPageChunk` cursor for pages over the chunk
  limit; cap at `MAX_CONTENT_CHARS`.
- Notion publication check: a published page returns blocks from
  `loadPageChunk`; an unpublished page returns an empty `recordMap` (verified
  on the second sample). An empty block map renders "This Notion page is not
  published", keeps the source link, and leaves generation disabled; it never
  says "no Markdown source".
- Gist: the raw URL; if the content is an `.ipynb` JSON, use the notebook
  extractor; otherwise the raw Markdown/text.
- The `lesson_v2` prompt labels the input "Source lesson material"; the
  generator takes the resolved text and source kind. `lesson_v1` remains.
- The activities panel shows the source rows. The generation panel shows the
  source kind and enables Generate. Video-only and quiz-only lessons keep the
  disabled explanation.

## 10. UI

- **Header:** `Live Metabase data: 648 cohorts · 10 courses · 39 tracks ·
  48 modules · 278 chapters · <reachable lessons>`. If the sample is used:
  `Sample data: ...`.
- **Cohort selectbox:** 648 live cohorts, sorted by start date descending then
  name; searchable. Filtering by master/date is a follow-up.
- **Course row:** the master name; caption "Master course · tracks are
  labelled by type and id".
- **Tracks:** `name · track_type · #id`; keys remain by id.
- **Modules/chapters/lessons:** lazy, visible only, as today.
- **Ordering:** modules, chapters, and lessons follow `module_order`,
  `chapter_order`, and `lesson_order` (slug lists), with name/id fallback.
- **Journeys:** the derived caption for an expanded track uses the live
  `user_journeys` query, labelled "derived from lesson links".
- **Lesson activities panel:** under the lesson card, before the generation
  controls:
  ```
  Activities
    Reading      Markdown
    Video        <url>
    HTML         <filename>
    Quiz         <title> · quiz · 10 min · 30 questions
    Assignment   <name>
    Coding test  <title>
  ```
  Icons by kind; no row when absent. Full URLs are links; bare filenames and
  paths are shown as text. Columns: Activity, Details, Link.
- **Generation source:** Markdown, Colab, Gist, and Notion lessons show the
  source kind and enable Generate. The Original tab shows the resolved text
  (capped preview for large notebooks); the source link is the stored URL.
  An unpublished Notion page shows "This Notion page is not published",
  keeps the link, and leaves Generate disabled. Video-only and quiz-only
  lessons stay disabled with the explanation; the activities panel shows why.
- **Refresh:** a sidebar or tree control clears the repository cache and
  re-runs the snapshot; lesson/activity caches are cleared.
- **Errors:** a Metabase failure shows a typed error and Retry; the page does
  not crash and does not silently substitute sample data.
- **First load:** a spinner; snapshot queries are cached for the session.

## 11. Security and privacy

- Read-only Metabase API; the key comes from `.env`, never printed, logged, or
  committed. `Settings` excludes it from `repr`.
- Only curriculum and cohort columns are queried. `user_journeys` is
  curriculum content, not student data; its lesson links are read for the
  derived journeys caption. No `Users`, progress, subscription, coach, or
  student tables. Cohort coach/champion ids are not selected.
- Generated content still receives only lesson text and curriculum names; no
  student data.
- Source fetch: only the stored `colab_url`, `gist_url`, `notion_id`, and
  `html_url` (with the CDN base); no arbitrary URLs. Timeouts and byte caps;
  the notebook/Notion/HTML text is capped; the generated HTML stays sanitized.
- The Notion call uses the public page id from `notion_id`; no token. A
  private page is reported, not bypassed.
- `.env.example` documents the two variable names with empty values.

## 12. Testing

- **Client:** a fake transport; 200 and 202 parsing; HTTP error, timeout, and
  malformed JSON; the key never appears in an exception message.
- **Repository:** canned snapshot rows; visibility; reachable counts; track
  labels; per-chapter lessons; activity kinds and quiz double-encoding; the
  2,000-row guard/pagination; a cohort with a null course hidden.
- **Sample repository:** `list_lesson_activities`, track types, and the same
  contract tests.
- **UI:** `AppTest.from_function` with a fake service for live-specific
  labels, activities, and ordering; the existing `app.py` tests set
  `METABASE_URL` and `METABASE_API_KEY` to empty strings so the sample
  repository is used. Only present activities; material-only generation
  disabled; error and refresh states.
- **No network in tests.** No test constructs a real Metabase client or opens
  a socket. The live check stays manual (the spike demonstrated it).
- **Ordering:** newline-separated slug lists, missing items, and null lists.
- **URL rendering:** full URLs vs bare filenames/paths.
- **Journeys:** derived live journeys from a fake link set; no student tables.
- **Sources:** precedence (Markdown, Colab, Gist, Notion, HTML, none); a fake
  fetcher for each; notebook cell extraction; Notion block extraction and
  pagination; Gist notebook/plain text; URL/ID building; caps; errors; the
  `lesson_v2` prompt; generation from the resolved text; a missing source
  disables.
- **Notion publication:** a published block map extracts; an empty block map
  renders "not published" and leaves generation disabled.
- **Activities table:** present rows only; link vs mention; `assignment_link`;
  quiz counts; published/unpublished Notion.
- **Contract:** sample and live implementations satisfy
  `CurriculumRepository`.

## 13. Migration

- Add the config, client, repository, models, UI, and tests.
- Add `HTML_CDN_BASE_URL` (optional) to config and `.env.example`; add
  `lesson_v2`; the sample repository supplies a source; the live repository
  exposes `content`, `colab_url`, `gist_url`, `notion_id`, `html_url`.
- Replace/remove `metabase_spike.py`; keep the sample.
- `notes.md`: D-019 (Metabase read-only primary; master grouping; variant
  labels; D-018 applies live), the verified live facts, and the open questions.
- Remove the stale "course→tracks via programme" statement from the earlier
  design and note the correction.

## 14. Open questions

- Exact reachable lesson count (computed in implementation).
- Cohort filtering by master/date; 648 cohorts in one selectbox.
- Coding problem counts.
- Whether the activities panel should also badge lesson rows in the tree.
- A non-public Notion page shows "not published" and stays disabled; the page
  must be published to be generatable. A Notion integration token would be an
  alternative but none is available.
- The CDN base for `html_url`; without it, HTML-source generation is disabled.
- Notebook sizes (the sample is ~4.1 MB); the generator cap/preview choice.
- GitHub raw/gist rate limits at scale; the app caches per lesson.
- Metabase query performance/timeouts; source fetches are separate.
- Video transcripts remain out of scope.
- Sample fallback on a configured-but-down Metabase: Retry only, or an
  explicit "Use sample" button.
