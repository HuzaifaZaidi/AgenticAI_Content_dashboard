# Design — Course-first curriculum navigation

Date: 2026-11-07. Status: accepted.
Supersedes the course grouping in D-017 (`course = master_track_name`).

## 1. Problem

The running app shows `Cohort DS2609A` followed by four tracks:
`AI Engineering · specialisation · #33/#57/#60/#62`, and hides the tracks
the cohort actually receives.

Verified root cause (read-only Metabase, 2026-11-07):

- `cohort DS2609A` has `courseId = 33` (RR `cohort`).
- Track 33 has `master_track_name = 'AI Engineering'`.
- The repository returns every track sharing that master name: 33, 57, 60, 62.
- Those are four distinct rows, but they are not the cohort's curriculum.

The cohort's real curriculum, verified live:

```
components_course_cohorts.id 891 (cohort_id 09c3f083-…, "Cohort DS2609A")
  -> user_journeys_components.entity_id = 33   (component_type 'course.cohort', field 'cohort')
  -> user_journeys_learn_content_links: journey 33 -> course_content 34
  -> course_contents 34 "Professional Certification in AI Systems & Data Science"
  -> tracks_learn_content_links -> tracks 75, 76, 77, 79
```

So the UI shows four unrelated variants and omits 75 (Agentic AI Engineering),
76 (Data Intelligence Engineering), 77 (AI Forward Deployed Engineering), and
79 (Applied AI Research).

The user's independent example also verifies end to end: component 1 ->
journey 3 -> content 2 -> tracks 44, 47, 64, 65, 66; track 44 -> module 3 ->
chapter 67 -> lesson 47.

## 2. Required navigation

`Course / Curriculum -> Cohort -> Track -> Module -> Chapter -> Lesson`

1. First selector: visible `course_contents`, labelled `Course / Curriculum`.
   The business `courses` table mapping is unverified and is not used.
2. Second selector: only cohorts associated with that course content through
   the verified journey chain. It defaults to `— choose a cohort —`; the tree
   renders only after a cohort is chosen.
3. Tree: only tracks linked to that exact course content by
   `tracks_learn_content_links`, in `course_contents.track_order`.
4. Modules/chapters/lessons follow `tracks.module_order`,
   `course_modules.chapter_order`, `learn_chapters.lesson_order`.
5. Selecting a lesson keeps using the existing `LessonPath` and generation
   panel without changing generation behaviour.

## 3. Data model

| UI entity | Backing record | Notes |
|---|---|---|
| Course / Curriculum | `course_contents` | `id`, `name`, `slug`, `track_order` |
| Cohort | `components_course_cohorts` + RR `cohort` | joined by `cohort_id = cohort.cohortId`; RR supplies `courseType` and `startDate`; journey links come from both `user_journeys_learn_content_links` and `user_journeys_alma_x_learn_content_links` |
| Track | `tracks` | reached through `tracks_learn_content_links`; distinct `id` preserved |
| Module / Chapter / Lesson | existing tables | visibility unchanged (D-018) |

Cross-database joins are done in Python because Metabase cannot join RR (db 2)
and Strapi (db 79) in one query.

Both declared journey-to-content link tables are unioned. The standard table
alone leaves 204 cohorts unreachable; the AlmaX table covers them. A cohort
with no reachable curriculum (no journey -> content link to a content with
linked tracks) is shown under `Cohorts without a verified curriculum` with an
explanation, never assigned to a course by guesswork. A global
`Find a cohort (any course)` selector sets the
course and cohort automatically; changing the course filters the cohort list.

## 4. Ordering

All four order columns are newline-separated slug lists:

- `course_contents.track_order` -> `tracks.slug`
- `tracks.module_order` -> `course_modules.slug`
- `course_modules.chapter_order` -> `learn_chapters.slug`
- `learn_chapters.lesson_order` -> `course_lessons.slug`

A linked record whose slug is absent from the list sorts after listed records
by `(name, id)`. Obsolete slugs are ignored. Never order by database id alone.
Live example: content 34's `track_order` names a fifth slug,
`deep-ai-engineering-a3s-ds-v1-uj-33`, with no linked track; it is ignored.

## 5. Labels

- Course: `name`; if two visible courses share a name, append `· #<id>`.
- Track: `name`; if two tracks in the same course share a name, append
  `· <track_type>` and `· #<id>`. Never deduplicate by name.
- Lesson: keep the existing `name · #<id>`.
- Caption: `Tracks linked to this curriculum (course_contents).`

## 6. Non-goals

- No business `courses` mapping.
- No student, enrollment, progress, coach, or PII data.
- No writes to Strapi or Metabase.
- No change to generation logic, prompts, model integration, HTML/Markdown
  handling, preview, editing, download, settings, or history.
- Empty modules, chapters, and lessons stay hidden (D-018). Every track linked
  to the selected course content is shown; a track with no authored lesson is
  a leaf with a `No authored lessons yet.` note (D-033).

## 7. Acceptance criteria

1. Course selector appears first and lists only course contents with at least
   one linked track (which may contain no authored lesson) and at least one
   linked cohort.
2. Cohort selector lists only cohorts linked to the selected course content,
   starts at `— choose a cohort —`, and does not auto-select the first row.
3. Track list equals the independent `tracks_learn_content_links` result for
   that course content; unrelated master-name variants do not appear.
4. Tracks 33/57/60/62 do not appear for DS2609A; 75/76/77/79 do. Tracks
   76/77/79, whose lessons are empty placeholders, appear as leaves with the
   `No authored lessons yet.` note.
5. Distinct track IDs with identical names are both rendered.
6. Modules, chapters, and lessons follow stored slug order with a deterministic
   fallback.
7. Selecting a lesson still fills `Generate Content for Lesson`.
8. Every RR cohort is reachable: assigned cohorts appear under their course;
   the 22 with no reachable curriculum appear under
   `Cohorts without a verified curriculum`.
9. Searching a cohort in the global finder sets its course and cohort;
   changing the course filters the cohort list.
10. All existing tests pass; generation, history, and export pages unaffected.
11. Every database statement is a read-only `SELECT`.
