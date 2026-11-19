# Parity checklist — Streamlit vs FastAPI frontend

Build the React frontend once, then run both apps on the same machine
with the same data:

```bash
cd frontend && npm ci && npm run build && cd ..

.venv/Scripts/python.exe -m streamlit run app.py --server.port 8501
.venv/Scripts/python.exe -m uvicorn dashboard.api.main:app --port 8000
```

Open <http://localhost:8501> and <http://localhost:8000> side by side.
Tick every row. The Streamlit test suite remains the source of truth for
the expected behaviour; the test name in the last column identifies the
check that pins it.

## Shell and data source

| # | Step | Expected | Streamlit test |
|---|---|---|---|
| 1 | Load either app | Title `Alma Content Studio`, the subtitle, sidebar navigation, and the counts line appear | `test_app_starts_with_a_cohort_placeholder`, `test_history_page_starts_empty` |
| 2 | Compare the sidebar data caption | `Data: LIVE Metabase` or `Data: SAMPLE (synthetic)` matches | `test_config*` |
| 3 | With Metabase unreachable | The same warning banner and sample counts appear; the app still works | `test_repository_factory*` |
| 4 | Click Reload data | Data refetches; course, cohort, tree, and selection stay usable | manual |

## Curriculum filters

| # | Step | Expected | Streamlit test |
|---|---|---|---|
| 5 | Open Curriculum | `Find a cohort (any course)`, `Course / Curriculum`, `Cohort` in that order; cohort starts at `— choose a cohort —` | `test_app_starts_with_a_cohort_placeholder` |
| 5a | Type into any of the three filters | The list narrows as you type; ArrowUp/ArrowDown moves, Enter selects, Escape restores the previous value | manual (Streamlit selectboxes are searchable) |
| 6 | Choose a course | Its cohorts appear; tree and panel stay empty | `test_switching_courses_filters_cohorts_and_clears_selection` |
| 7 | Choose the same cohort after a course switch | Expansion and selection are empty | `test_switching_cohorts_clears_expansion_and_selection` |
| 8 | Pick a cohort in the finder | Course and cohort switch automatically | `test_find_a_cohort_sets_its_course_and_cohort`, `..._same_course` |
| 9 | Manually change the cohort | The finder returns to its placeholder | `test_manual_cohort_change_clears_the_finder_selection` |
| 10 | Choose the cohort placeholder | The finder clears; tree and panel empty | `test_choosing_the_cohort_placeholder_clears_the_finder` |
| 11 | Pick an unassigned cohort via the finder | The `Cohorts without a verified curriculum` course and the explanation appear | `test_find_a_cohort_can_reach_an_unassigned_cohort`, `test_unassigned_cohorts_are_visible_in_their_own_group` |
| 12 | Compare duplicate course/track/cohort names | `· #id`, track type, and `(#id)` suffixes match | `test_duplicate_course_names_show_id`, `test_duplicate_track_names_show_type_and_id` |

## Tree

| # | Step | Expected | Streamlit test |
|---|---|---|---|
| 13 | Select a cohort | Course heading, `Tracks linked to this curriculum (course_contents).`, tracks as leaves | `test_course_and_tracks_render_under_the_cohort` |
| 14 | Expand track → module → chapter | Each level loads only when opened; lessons appear with `name · #id` | `test_expanding_track_module_chapter_reveals_lessons` |
| 15 | Expand a track with no lessons | `No authored lessons yet.` | `test_track_without_authored_lessons_shows_a_note` |
| 16 | Expand a track with journeys | `Journeys (derived from lesson links): …` | `test_journeys_for_track_returns_derived_matches` |
| 17 | Compare empty nodes | Empty tracks remain visible as leaves; empty modules/chapters/lessons are hidden | `test_empty_nodes_are_not_rendered`, `test_empty_lesson_is_not_rendered` |
| 18 | Select a lesson | It is highlighted; the panel fills | `test_selecting_a_lesson_fills_the_generation_panel` |

## Lesson panel

| # | Step | Expected | Streamlit test |
|---|---|---|---|
| 19 | Select a lesson | Name, breadcrumb (`/` separated), `Strapi lesson ID`, activities table with `Open` links | `test_selected_lesson_shows_strapi_id_and_activity_links` |
| 20 | Any selection | Lesson source text never appears | `test_selecting_lesson_does_not_render_source_content` |
| 21 | Activities fail to load | The activity error appears; the rest of the panel works | manual |
| 22 | No key configured | Warning; Generate disabled; no job possible | `test_generation_without_a_key_asks_for_one` |
| 23 | Set a key in Settings | Status `Configured for this session`; Generate enables | `test_session_key_enables_generation`, `test_save_stores_key_and_model_in_session` |
| 24 | Inspect options | HTML and quiz checked; `5 / 8 / 10 / Custom`; custom 1–20; difficulty `Mixed` default | `test_settings_page_renders_deepseek_fields`, `test_custom_quiz_count_field_appears_and_accepts_a_value` |
| 25 | Uncheck both and generate | `Select HTML, quiz, or both.` | `test_custom_quiz_count_field...` |

## Generation and output

| # | Step | Expected | Streamlit test |
|---|---|---|---|
| 26 | Generate both kinds | Stage text progresses; both tabs populate; metadata `model · prompt · in / out tokens` | `test_successful_generation_is_saved_and_enables_download` |
| 27 | HTML tab | Preview renders the sanitised `full_html`; `Edit` disabled; `Download HTML` enabled | same |
| 28 | Quiz tab | Q1 open; A–D options; `Correct: …`; `If correct:`; `If incorrect:` only when different; `Difficulty:` | `test_identical_explanations_render_once` |
| 29 | Download HTML | Standalone HTML file with the lesson name; no scripts | `test_export*` |
| 30 | Download Excel | `.xlsx` with the 20-column TMC header, `Group` = lesson name, 1-based `CorAns`, formula-like cells as text | `test_export*` |
| 31 | Lesson with no usable source | `This lesson has no usable source.`; no model call | `test_material_only_lesson_reports_no_source_without_calling_model` |
| 32 | Unpublished Notion page | `This Notion page is not published; generation is unavailable.` | `test_unpublished_notion_message_and_no_generation` |
| 33 | Source fetch failure | `Could not load the lesson source: {error}` | manual |
| 34 | One kind fails | The other still succeeds; the failed tab shows its error | API `test_one_kind_can_fail_while_the_other_succeeds` |
| 35 | History save fails | Warning `Generated, but could not save to history: …`; output still usable | API `test_history_failure_is_a_warning...` |
| 36 | Select another lesson | The previous lesson's output is hidden; tabs reset to HTML | manual |
| 37 | Empty output tabs | The two current empty messages appear | manual |

## History

| # | Step | Expected | Streamlit test |
|---|---|---|---|
| 38 | Open with no generations | `No generations yet. Generate a lesson or quiz to start the history.` | `test_history_page_starts_empty` |
| 39 | After generating | Lesson, Kind, Prompt, Model, Tokens (`in / out`), Created (UTC), newest first, 100 max | API `test_history_matches_generation_rows` |

## Settings and sessions

| # | Step | Expected | Streamlit test |
|---|---|---|---|
| 40 | Open Settings | Status, current model, base URL, editable form | `test_settings_page_renders_deepseek_fields` |
| 41 | Save a key and model | Success message once; status configured; key never displayed | `test_save_stores_key_and_model_in_session` |
| 42 | Save a blank key | The existing session key is kept | `test_blank_key_keeps_the_session_key` |
| 43 | Tick remove and save | Status unconfigured; Generate disables | `test_remove_key_clears_the_session_key` |
| 44 | New key and remove together | `Choose either a new key or removal, not both.` | `test_rejects_a_new_key_and_clear_together` |
| 45 | Key with a space | `API key must not contain spaces or line breaks.` | manual |
| 46 | Model with a space | `Model must be a non-empty name without spaces or line breaks.` | manual |
| 47 | Refresh the page | Session key is gone; Settings shows `Not configured` | API session tests + manual |
| 48 | Open a second tab | Independent session; its own Settings state | API `test_two_sessions_are_independent` |
| 49 | Open a second browser | Same as above; one user's key is never visible | manual |

## Quiz review (new feature)

| # | Step | Expected |
|---|---|---|
| 56 | Open Generated Quiz | Each question is a card with Q number, difficulty, status, options, highlighted correct answer, and explanations |
| 57 | Reject a question | Its status becomes Rejected, the accepted/rejected counts update, and it remains visible under the All and Rejected filters |
| 58 | Use the All / Accepted / Rejected filters | Only matching questions appear |
| 59 | Accept all / Reject all | Counts update; rejecting all disables both downloads |
| 60 | Download Excel | Only accepted questions are in the workbook; the button label shows the accepted count |
| 61 | Download reviewed JSON | The JSON contains only accepted questions and is the integration handoff |
| 62 | Navigate to Settings and back, reopen the quiz | Accept/reject decisions are preserved for the current job |
| 63 | Start a new generation | Review decisions reset for the new job |

## Security and deployment

| # | Step | Expected |
|---|---|---|
| 50 | View page source / dev tools | No Metabase key, DeepSeek key, or lesson source text |
| 51 | Preview iframe | Sandboxed; scripts do not run |
| 52 | Request another session's job id | 404 |
| 53 | Exceed 10 generations in an hour | 429 `Generation limit reached. Try again later.` |
| 54 | Health check | `GET /api/health` returns `{"status":"ok"}` |
| 55 | Render deploy | Live URL shows LIVE data, key entry works, generation and downloads work |
