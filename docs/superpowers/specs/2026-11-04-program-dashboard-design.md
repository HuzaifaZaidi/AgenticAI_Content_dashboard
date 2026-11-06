# Design — Program Internal Dashboard

Date: 2026-11-04. Status: draft for approval.
See `docs/problem-statement.md` for the one-page problem statement.

## 1. Intent

Give AlmaBetter's curriculum team a read-only view of the Strapi curriculum,
then let them turn an existing lesson into two reviewable artifacts: an HTML
lesson and a 4-option MCQ quiz. The app renders both, allows editing and
validation, and exports HTML and TMC-format Excel.

## 2. Goals

1. Browse tracks → modules → chapters → lessons as the primary tree. For a
   selected track, show which journeys include it (derived).
2. Open one lesson and read its Markdown source.
3. Generate an HTML lesson grounded in that source.
4. Generate an MCQ quiz grounded in that source.
5. Review: preview, edit, validate.
6. Export: standalone HTML, quiz `.xlsx` in TMC format.
7. Keep a local record of every generation: model, prompt version, tokens,
   latency, and the human's edits.

## 3. Non-goals

- Writing to Strapi or any source database.
- Student progress analytics.
- Authentication, roles, multi-tenancy.
- Generating whole chapters or modules.
- Auto-publishing to Strapi from the app.

## 4. Anti-goals

These count as failure even if the app runs:

- Generated content that contradicts or invents beyond the source lesson.
- Unsafe HTML reaching the preview or export (`script`, `iframe`, event
  handlers, external tracking).
- Any modification to a source database.
- Student-identifiable data in a prompt or a log.
- A quiz Excel file the platform cannot import.

## 5. Constraints

- Source databases are read-only.
- Lesson bodies are Markdown (`course_lessons.content`), occasionally with
  embedded HTML such as a Google Sheets iframe inside a code fence.
- The app is internal and single-user; Streamlit is acceptable.
- Model calls go to DeepSeek. Prompts must avoid PII.

## 6. Approaches considered

### 6.1 UI

| Option | Verdict |
|---|---|
| Streamlit | Chosen. Python only, fastest to build and test |
| FastAPI + HTMX | Viable; 2–3x more code for no MVP benefit |
| FastAPI + React | Rejected; complexity without MVP value |

### 6.2 Data access

Chosen: **repository interface**, sample implementation first, MySQL second.

- `SampleLessonRepository` reads committed CSV/JSON evidence.
- `MySqlLessonRepository` uses a SELECT-only user when credentials exist.
- `MetabaseRepository` is a fallback only. Metabase is a BI tool; its API is
  session-based and not designed as an application backend.
- Every query is `SELECT`. A guard rejects any other statement before it
  reaches a driver.
- Credentials live in environment variables or a gitignored `.env`, never in
  code or commits.

### 6.3 AI design

Chosen: **two deterministic workflow steps**, not an agent.

```
lesson Markdown + titles -> [Lesson generator] -> validated HTML
lesson Markdown + titles -> [Quiz generator]   -> validated quiz JSON
```

Why not an agent: the steps are fixed, there are no tools to choose between,
and a single structured call per artifact is cheaper, testable, and easier to
audit. An agent would add a decision loop with nothing to decide. A third
call, the quality evaluator, is a later workflow step, still not an agent.

## 7. Architecture

```
Streamlit UI
  ├── Explorer page      (tree + lesson view)
  └── Review page        (preview, edit, validate, export)
        │
        ▼
Services (plain Python)
  ├── curriculum_service  (tree assembly)
  ├── generation_service  (prompting, retries, validation)
  └── export_service      (HTML file, TMC Excel)
        │                    │
        ▼                    ▼
Repositories            AI provider (DeepSeek)
  ├── Sample (now)        └── one function: complete_json()
  ├── MySQL (target)
  └── Metabase (fallback)
        │
        ▼
SQLite app database (generations, edits, evaluations)
```

Rule: the UI never calls a repository or the model directly. Services own all
logic, which is what makes them testable without Streamlit.

## 8. Data access contract

Repository methods:

```python
list_tracks() -> list[Track]
list_modules(track_id) -> list[Module]
list_chapters(module_id) -> list[Chapter]
list_lessons(chapter_id) -> list[LessonSummary]
get_lesson(lesson_id) -> Lesson   # includes Markdown content
list_journeys_for_track(track_id) -> list[Journey]  # reverse derived, labelled
```

Verified join path (from schema foreign keys):

```sql
tracks
  JOIN course_modules_learn_tracks_links  ON track_id
  JOIN course_modules                     ON course_module_id
  JOIN learn_chapters_learn_module_links  ON course_module_id
  JOIN learn_chapters                     ON learn_chapter_id
  JOIN course_lessons_learn_chapter_links ON learn_chapter_id
  JOIN course_lessons                     ON course_lesson_id
```

Ordering columns (`module_order`, `chapter_order`, `lesson_order`) are
`longtext` and probably hold ordered IDs. Their format must be verified against
live rows before the tree is considered correct. Until then, sort by `id`
and label the ordering as provisional.

### 8.1 Journey mapping (verified 2026-11-04)

`user_journeys` has no explicit link to `tracks`. It links directly to
`course_lessons` (5,323 rows). Tracks are therefore **derived**:

```sql
user_journeys
  JOIN user_journeys_locked_learn_lessons_links
  JOIN course_lessons_learn_chapter_links
  JOIN learn_chapters_learn_module_links
  JOIN course_modules_learn_tracks_links
  JOIN tracks
```

Observed from `samples/journey_track_probe.csv`: 11 of 25 journeys resolve to
at least one track, ranging from 1 to 47 tracks and 12 to 1,087 lessons. The
category path (`short_course_categories` → `track_categories` → `tracks`)
returned no track names and is not used.

Rules for the UI:

- Tracks are the primary root. Every edge below a track is an explicit foreign
  key; nothing is inferred.
- Journeys appear as a panel for the selected track, labelled "derived from
  lesson links", never as an assignment.
- A track with no journeys shows an explicit empty panel.
- Tracks with many lessons load lazily; do not fetch every lesson to render the
  top level.

## 9. AI components

### 9.1 Inputs

- Lesson Markdown, truncated to a configured character limit (to be set from
  observed data, not guessed).
- Track, module, and chapter names as context.
- No student data, no author identity, no email addresses.

### 9.2 Outputs and validation

Lesson generator returns JSON:

```json
{
  "title": "string",
  "objectives": ["string"],
  "sections": [{"heading": "string", "body_html": "string"}],
  "key_takeaways": ["string"],
  "full_html": "string"
}
```

Quiz generator returns JSON:

```json
{
  "questions": [
    {
      "question": "string",
      "options": ["A", "B", "C", "D"],
      "correct_index": 0,
      "correct_explanation": "string",
      "incorrect_explanation": "string",
      "difficulty": "easy|medium|hard"
    }
  ]
}
```

Validation, all programmatic:

- JSON parses and matches the schema.
- Exactly 4 options; `correct_index` in 0–3; no duplicate options.
- Between 5 and 10 questions (default to be confirmed).
- HTML is sanitized against an allowlist before storage or display.
- Content is checked for the required lesson sections.

On failure: one retry with the validation error appended to the prompt, then
surface the failure to the user. Never export without an explicit user action.

### 9.3 Prompt design

- System prompt: role, audience, source-grounding rule, output format.
- User prompt: titles, Markdown source, explicit JSON schema, no extra text.
- Versioned files in `prompts/lesson_v1.md` and `prompts/quiz_v1.md`.
- Store prompt version with every generation row.

## 10. App storage (SQLite)

Not the source database. A local file owned by the app.

```
generations(id, lesson_id, kind, model, prompt_version, input_hash,
            output_json, tokens_in, tokens_out, latency_ms, created_at)
edits(id, generation_id, edited_output, created_at)
evaluations(id, generation_id, rubric_json, score, notes, created_at)
```

SQLite is in the standard library, needs no server, and is transactional.

## 11. UI

Layout follows the filter-bar plus workspace format requested on 2026-11-05.

- **Sidebar:** Curriculum, Generation History, Settings. The latter two are
  honest placeholders until P9.
- **Header:** title, subtitle, and one line of counts from a single repository
  call.
- **Curriculum page:**
  - A cascading filter row: Track → Module → Chapter. Each selectbox loads only
    its parent's children.
  - A journey line under the filters, labelled as derived.
  - A lessons list in the left column, scoped to the selected chapter.
  - A generation panel on the right: selected lesson card, artifact
    checkboxes, question count, difficulty, Generate (disabled until P6), then
    tabs for Original, Generated HTML, and Generated Quiz.
  - Edit and Download sit inside each generated tab and stay disabled until
    P8/P9.
- **Content level:** lesson only. Module and chapter generation are out of
  scope.
- **No native tree:** the cascade plus lesson list avoids eagerly loading 84
  tracks and 16,973 lessons.

### 11.1 Lazy source loading

- Selecting a lesson shows its name, Strapi lesson ID, and an activity table
  with only the activity name and link. No Markdown or source content is
  fetched.
- Activity metadata is fetched once per lesson and cached for the session.
- Original lesson content is never rendered in the app.
- On Generate: fetch the lesson and activities, resolve the best source
  (linked Notion/HTML/notebook/Colab/gist first, then the lesson Markdown,
  then an assignment/project activity), then call the model with the resolved
  text.
- Successful resolutions are cached for the session; repeated clicks do not
  refetch external pages.
- Failures are reported at generation time: no source, unpublished Notion page,
  or a source fetch error.

Review and export behavior is unchanged:

- Preview renders sanitized HTML inside a sandboxed iframe.
- Download buttons produce a standalone `.html` file and the TMC `.xlsx`.
- Export is available immediately after generation; there is no formal
  approval gate. The user reviews at their discretion before downloading.

## 12. Security and privacy

- SELECT-only database user; statement guard in code.
- HTML sanitization allowlist; iframes and scripts removed.
- Secrets from environment, never committed.
- Prompts and logs contain curriculum text only.
- URLs in generated content restricted to an allowlist if needed.

## 13. Testing and evaluation

- Unit: Markdown extraction, schema validation, sanitizer, Excel writer.
- Integration: generation service against a fake provider.
- Contract tests: repository interface satisfied by sample and MySQL.
- Golden evaluation set: 20–50 anonymized lessons, run in Phase 4.
- Checks: source grounding, HTML structure, quiz answer correctness,
  adversarial input handling.

## 14. Cost estimate

Rough per lesson: input ~2,000–4,000 tokens (source plus prompt), output
~1,500–3,000 tokens for HTML and quiz. Expect roughly 5,000–7,000 tokens per
lesson for both artifacts. Measure actual usage in Phase 3 and set the model
and pricing then; do not treat this estimate as verified.

## 15. Milestones

1. Project skeleton, config, sample repository, tests.
2. Tree explorer.
3. Lesson view.
4. Lesson generator with validation and preview.
5. Quiz generator, rendered quiz, TMC Excel export.
6. SQLite persistence and versioning.
7. Evaluation harness and hardening.

## 16. Open questions

- Will a read-only MySQL user be issued, and for which host?
- Exact DeepSeek model ID and pricing available to this key.
- Maximum lesson length to send in one prompt.
- Default number of quiz questions and difficulty mix.
- Excel `Group` value: lesson name or chapter name.
- Standalone HTML: include a full document wrapper or only the fragment?
- Are journeys 4 and 6 master journeys? They link 42 and 47 tracks and over
  1,000 lessons each, so the UI must not expand them eagerly.
