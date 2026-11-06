# Design — Cohort-first curriculum tree

Date: 2026-11-05. Status: approved 2026-11-06.
Amendment 2026-11-06: empty curriculum nodes are hidden, not labelled
(D-018). The per-node empty messages in §9.2 are superseded.

Supersedes: D-013 (tracks as the primary root) and D-015 (cascade filter bar).
Related: `2026-11-04-program-dashboard-design.md`.

## 1. Intent

The program team thinks in batches, so the explorer starts at cohort level and
drills down as a tree:

```
Cohort -> Course -> Tracks -> Modules -> Chapters -> Lessons -> HTML/Quiz
```

One cohort is one batch of students enrolled in a single course. The course
contains one or more tracks. Everything from tracks downward already exists and
is tested; this change adds the cohort and course levels and replaces the
cascade filter bar with a lazy tree.

## 2. Goals

1. Select a cohort and see its single course.
2. Navigate tracks -> modules -> chapters -> lessons in a tree, fetching a
   branch only when it is opened.
3. Select a lesson and generate HTML/quiz from the existing right-hand panel.
4. Show the full path (cohort / course / track / module / chapter) on the
   selected lesson.
5. Leave the verified chain below tracks unchanged.

## 3. Non-goals

- Global search across every lesson. Deferred; the tree loads lazily.
- Generating content for a whole chapter, module, track, course, or cohort.
- Student, enrollment, or progress data. Cohort names and dates only.
- A native Strapi tree widget or any write path.
- Publishing to Strapi.

## 4. Anti-goals

These count as failure even if the page renders:

- Inventing a cohort -> track assignment the schema does not support.
- Presenting the derived course -> tracks grouping as a declared assignment.
- Eagerly loading 84 tracks or 16,973 lessons to draw the tree.
- Sending cohort names, dates, or any student data to the model.

## 5. Constraints

- Streamlit remains the UI (D-009). No new dependency for the tree.
- Source databases are read-only.
- Streamlit reruns the script, so tree expansion and selection live in
  `st.session_state`.
- The existing repository contract below tracks is preserved.

## 6. Data mapping

### Verified

| Edge | Evidence |
|---|---|
| `cohort.courseId -> tracks.id` | relation kind `cross-db`, "checked: 100% of a 2,000-row sample matched". 638 cohorts; 3% null `courseId` in the sample profile. |
| `tracks -> programme` | `tracks_program_name_links` (193 rows; 84 distinct tracks, 5 programmes; both columns declared foreign keys). |
| `tracks -> course_modules` | `course_modules_learn_tracks_links` |
| `course_modules -> learn_chapters` | `learn_chapters_learn_module_links` |
| `learn_chapters -> course_lessons` | `course_lessons_learn_chapter_links` |

### Derived

`Course -> Tracks`. A cohort's course is stored as a row in `tracks`
(`cohort.courseId`). That row links to a `programme`; the programme's linked
tracks are the course's tracks. Both hops have declared foreign keys, but the
schema declares no direct course -> tracks relation, so the UI labels the
course's track list **derived from the programme**.

A track may link to more than one programme (193 links for 84 tracks). The
adapter will pick the lowest programme id and surface a warning; this must be
verified against live rows before the MySQL adapter is trusted.

Cohorts with a null `courseId`, or whose course has no usable track, are
hidden (D-018).

## 7. Approaches considered

### 7.1 Top-level grouping

| Option | Verdict |
|---|---|
| Cohort root -> one course -> tracks via programme | Chosen. Matches the requested entry point and the image's one-course / several-tracks shape. |
| Programme root -> tracks | Rejected. Entry point is not a cohort. |
| Track-category root -> tracks | Rejected. No cohort level at the top. |
| Cohort root -> one track only | Rejected. True to the single link, but it cannot show several tracks as requested. |

### 7.2 Tree implementation

| Option | Verdict |
|---|---|
| A. Pure Streamlit lazy tree (buttons + session state + CSS indent) | Chosen. No new dependency, testable with `AppTest`, fits lazy loading. |
| B. Third-party tree component (`streamlit-antd-components`, `streamlit-tree-select`) | Rejected. New dependency, and the data model may not support lazy branches. |
| C. Custom bidirectional Streamlit component | Rejected. Node build and maintenance are not justified for an internal MVP. |

## 8. Domain model and repository contract

```python
@dataclass(frozen=True)
class Cohort:
    id: str
    name: str
    course_id: int | None
    course_type: str = ""
    start_date: str = ""

@dataclass(frozen=True)
class Course:
    id: int
    name: str

@dataclass(frozen=True)
class Track:
    id: int
    course_id: int
    name: str
```

`Module`, `Chapter`, and `Journey` are unchanged. `LessonSummary` and
`Lesson` gain `materials: tuple[str, ...]`, the kinds of material available
(for example `reading`, `video`, `quiz`).

Repository protocol:

```python
list_cohorts() -> list[Cohort]
get_course(course_id: int) -> Course
list_tracks(course_id: int) -> list[Track]
counts() -> CurriculumCounts          # adds cohorts and courses
list_modules(track_id) -> list[Module]
list_chapters(module_id) -> list[Chapter]
list_lessons(chapter_id) -> list[LessonSummary]
get_lesson(lesson_id) -> Lesson
list_journeys_for_track(track_id) -> list[Journey]   # unchanged, derived
```

`SampleCurriculumRepository` indexes the new `courses` and `cohorts` fixtures
and validates both foreign keys, like the existing levels.

Visibility invariant: every `list_*` method returns only nodes whose subtree
contains a usable lesson. A lesson is usable when it has Markdown, a source
link, or a linked activity. `counts()` counts only nodes reachable from a
visible cohort. A MySQL adapter must express this with `EXISTS` predicates and
must not return unfiltered rows: the UI has no per-node empty messages.

## 9. UI

### 9.1 Layout

```
+ Curriculum Explorer ----------------------+  + Generate Content ----------------+
| Cohort [MS-CS-Jan-25 v]                   |  | Lesson: What is Python?           |
|                                           |  | Cohort / Course / Track / Module  |
| v Course: MS in Computer Science          |  | ...                               |
|   v Track: Data Science                   |  | [HTML] [Quiz]  [Generate]         |
|     v Module 1: Python Foundations        |  |                                   |
|       v Chapter 1: Getting Started        |  | Lesson (HTML) | Quiz (MCQs)       |
|         * Lesson 1: What is Python?  <    |  |                                   |
|         * Lesson 2: Installation          |  |                                   |
|       > Chapter 2: Python Basics          |  |                                   |
|     > Module 2: Data Manipulation         |  |                                   |
|   > Track: Machine Learning               |  |                                   |
+-------------------------------------------+  +-----------------------------------+
```

### 9.2 Left pane behavior

- Cohort selectbox, sorted by `start_date` descending then name. The caption
  shows course type and start date when present.
- The course row is a folder row, always expanded because a cohort has exactly
  one course. Its label includes "(tracks derived from programme)".
- Track, module, and chapter rows are toggle buttons: `v` when open, `>` when
  closed. Clicking fetches the children only when the node opens.
- Lesson rows are leaf buttons. The selected lesson is rendered with
  `type="primary"` and stays highlighted across reruns.
- Changing the cohort clears the expanded set and the selected lesson.
- A journeys caption appears below the tree for the selected track, labelled
  "derived from lesson links", as today.
- Empty nodes are hidden, not labelled: a cohort, course, track, module, or
  chapter is rendered only when its subtree contains a usable lesson. A
  lesson is usable when it has Markdown, a source link, or a linked activity.
  If nothing is usable, one global message is shown.
- Icons use Streamlit Material icon syntax in button labels. Indentation uses
  the `st-key-<key>` CSS class available in Streamlit 1.40+; if that proves
  fragile, fall back to spacer columns.

### 9.3 State

```python
st.session_state["selected_cohort_id"]   # str | None
st.session_state["expanded_nodes"]       # set[str], e.g. "track:1", "module:10"
st.session_state["selected_lesson_id"]   # int | None
```

Button keys are stable per entity: `tree_track_{id}`, `tree_module_{id}`,
`tree_chapter_{id}`, `tree_lesson_{id}`. Tests drive these keys.

### 9.4 Right pane

The existing generation panel is reused. Changes:

- The lesson card breadcrumb becomes `Cohort / Course / Track / Module /
  Chapter`.
- The panel is empty until a lesson is selected.
- Artifact checkboxes, question count, difficulty, Generate, and the
  Original/HTML/Quiz tabs stay as they are.

## 10. Generation

- `generate_lesson` keeps its current signature and prompt. The lesson source
  does not change by cohort, so cohort and course names are UI context only,
  not prompt input.
- Quiz generation remains the P7 placeholder.
- Edit and Download remain disabled until P8/P9.

## 11. Sample data

`data/sample_curriculum.json` gains:

```json
"courses": [
  {"id": 1, "name": "MS in Computer Science"},
  {"id": 2, "name": "Web Development Program"}
],
"cohorts": [
  {"id": "C-2025-01", "name": "MS-CS Jan 2025", "course_id": 1,
   "course_type": "data-science", "start_date": "2025-01-06"},
  {"id": "C-2025-02", "name": "MS-CS Feb 2025", "course_id": 1,
   "course_type": "data-science", "start_date": "2025-02-03"},
  {"id": "C-2025-03", "name": "Web Dev Jan 2025", "course_id": 2,
   "course_type": "web3", "start_date": "2025-01-06"}
]
```

Each existing track gains a `course_id`. The fixture stays synthetic and keeps
its `_note` warning.

## 12. Tests

Update:

- `tests/test_sample_repository.py`: cohort/course listings, new
  `list_tracks(course_id)` signature, broken foreign keys for both new levels,
  duplicate ids.
- `tests/test_explorer.py`: hierarchy walk, breadcrumb, counts, AppTest
  navigation driven by button keys, generation controls after selecting a
  lesson, history placeholder.

Add:

- Cohort selection shows its course and tracks.
- Opening a track reveals modules; opening a module reveals chapters; opening
  a chapter reveals lessons.
- Selecting a lesson updates the generation panel and breadcrumb.
- Switching cohorts clears expansion and selection.
- Empty cohorts, tracks, modules, chapters, and lessons are absent from the
  UI; a material-only lesson remains visible.
- Lazy loading: with a counting fake repository, `list_modules` is not called
  for a collapsed track.

## 13. Decisions recorded

- **D-017**: Cohort-first lazy tree; one course per cohort; course -> tracks
  derived from the track's programme and labelled derived; pure Streamlit tree;
  generation remains lesson-level. Supersedes D-013 and D-015.

## 14. Open questions

- Verify `course -> tracks` against live rows (and whether the course row maps
  to exactly one programme).
- How to filter or order 638 cohorts in the selector (course type, active
  batch, start date).
- Whether global search is wanted later; the tree is lazy by design.
- Whether cohort/course names should ever enter the generation prompt.
