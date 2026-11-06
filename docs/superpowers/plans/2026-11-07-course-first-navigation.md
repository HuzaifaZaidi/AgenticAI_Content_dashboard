# Course-First Curriculum Navigation Implementation Plan

> **Execution note (2026-11-07):** During Task 4 the user ruled that every
> track linked to the selected course content must appear, including tracks
> whose lessons are all empty placeholders. Those tracks render as leaves with
> a `No authored lessons yet.` note (D-033). Live verification also found a
> cohort column-index bug that the fake fixture had masked; both are fixed in
> the final commits. The spec and `notes.md` reflect the final behaviour.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the derived `master_track_name` course grouping with the verified `course_contents` -> cohort -> track chain, so every linked track appears and no unrelated track does.

**Architecture:** The repository gains a course-first contract: `list_courses()` returns visible `course_contents`, `list_cohorts(course_id)` returns only cohorts joined through `components_course_cohorts`/`user_journeys_components`/`user_journeys`, and `list_tracks(course_id)` returns only tracks from `tracks_learn_content_links`, ordered by `course_contents.track_order`. The Streamlit UI adds a Course / Curriculum selector above the existing Cohort selector and keeps the generation panel untouched.

**Tech Stack:** Python 3.12, Streamlit, pytest, stdlib `urllib` Metabase client. No new dependency.

**Spec:** `docs/superpowers/specs/2026-11-07-course-first-navigation-design.md`

## Global Constraints

- Source data is read-only. Every statement is a `SELECT`; no DDL or DML.
- Do not send student-identifiable data to an AI model.
- Keep `render_generation_panel`, `render_quiz`, `_resolve_source`, `_save_generation`, `SourceResolver`, generators, storage, and export unchanged.
- Preserve distinct database IDs; never deduplicate tracks, courses, or cohorts by name.
- Order by stored slug lists, never by ID alone; ignore obsolete slugs and fall back deterministically by `(name, id)`.
- Do not hardcode live IDs (33/57/60/62/75/76/77/79/34) in application code. Tests may use them as fixture values.
- Run commands from `C:/Users/kamra/orca/workspaces/AgenticAI_Content_dashboard/Project_setup` with `.venv/Scripts/python.exe`.
- Never commit `.env`, `.venv`, or secrets.
- Working branch: `HuzaifaZaidi/course-first-navigation`, based on `live-metabase` at `5959e62`, with the pre-existing WIP preserved in commit `1365254`.

## Review Focus

- A `track_order` containing obsolete slugs: linked tracks must still appear, listed tracks first, unlisted tracks after by `(name, id)`.
- Two tracks with the same name (and even the same `track_type`): both rendered, with distinct widget keys and disambiguating labels.
- A cohort linked to more than one course content: it appears under each course with that course's ID, and switching courses clears the old cohort selection.
- Shared modules/chapters across tracks: widget keys include track and module/chapter IDs, so both expanded branches remain unique.
- Metabase failure, a missing RR cohort row, or a component with no journey: no crash; the app falls back honestly or omits the unreachable node.

---

## Task 1: Course-first selector on sample data

**Files:**
- Modify: `src/dashboard/repositories/base.py:36-51`
- Modify: `src/dashboard/services/explorer.py:27-28`
- Modify: `src/dashboard/repositories/sample.py:100-140,195-213`
- Modify: `src/dashboard/ui/curriculum.py:35-38,459-497`
- Test: `tests/test_sample_repository.py`, `tests/test_explorer.py`

**Interfaces:**
- Consumes: `Course.id` remains the course-content ID; `Cohort.course_id` remains the selected course-content ID.
- Produces:
  - `CurriculumRepository.list_courses() -> list[Course]`
  - `CurriculumRepository.list_cohorts(course_id: int) -> list[Cohort]` (raises `NotFoundError` for an unknown course)
  - `ExplorerService.list_courses()` and `ExplorerService.list_cohorts(course_id)`
  - UI widget keys `filter_course` and `filter_cohort`; session key `active_course_id`; `active_cohort_id` stores `(course_id, cohort_id)`.

- [ ] **Step 1: Write the failing service and repository tests**

Add to `tests/test_sample_repository.py`:

```python
def test_courses_are_only_those_reachable_from_a_cohort(repo):
    assert [course.name for course in repo.list_courses()] == [
        "MS in Computer Science",
        "Web Development Program",
    ]


def test_cohorts_are_filtered_by_course(repo):
    assert [cohort.name for cohort in repo.list_cohorts(1)] == [
        "MS-CS Feb 2025",
        "MS-CS Jan 2025",
    ]
    assert [cohort.name for cohort in repo.list_cohorts(2)] == [
        "Web Dev Jan 2025"
    ]


def test_unknown_course_raises_when_listing_cohorts(repo):
    with pytest.raises(NotFoundError):
        repo.list_cohorts(999)
```

Update `test_cohorts_are_sorted_by_start_date_then_name`, `test_empty_cohorts_are_hidden`, and `test_empty_journeys_never_appear` to call `list_cohorts(<course_id>)` instead of the old no-argument method.

Add to `tests/test_explorer.py`:

```python
def test_service_lists_courses(service):
    assert [course.name for course in service.list_courses()] == [
        "MS in Computer Science",
        "Web Development Program",
    ]


def test_service_filters_cohorts_by_course(service):
    assert [cohort.name for cohort in service.list_cohorts(1)] == [
        "MS-CS Feb 2025",
        "MS-CS Jan 2025",
    ]
    assert [cohort.name for cohort in service.list_cohorts(2)] == [
        "Web Dev Jan 2025"
    ]
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_sample_repository.py tests/test_explorer.py -q`

Expected: FAIL with `AttributeError: ... has no attribute 'list_courses'`.

- [ ] **Step 3: Implement the contract and both repositories**

`base.py`: replace `list_cohorts()` with `list_courses()` and `list_cohorts(course_id: int)`. Document that `course_id` is a `course_contents.id`, and that a course is visible only when it has at least one linked cohort and one visible track.

`explorer.py`: add

```python
def list_courses(self) -> list[Course]:
    return self._repo.list_courses()

def list_cohorts(self, course_id: int) -> list[Cohort]:
    return self._repo.list_cohorts(course_id)
```

`sample.py`: build `self._visible_courses` from `_visible_cohorts` (a course is visible when a visible cohort references it), sorted by `(name, id)`; `list_courses()` returns a copy. `list_cohorts(course_id)` raises `NotFoundError` when `course_id not in self._courses`, then filters `_visible_cohorts` by `course_id` and applies the existing sort (name, then `start_date` descending).

- [ ] **Step 4: Run the data-layer tests to verify they pass**

Run: `.venv/Scripts/python.exe -m pytest tests/test_sample_repository.py tests/test_explorer.py -q -k "course or cohort or count"`

Expected: PASS.

- [ ] **Step 5: Update the UI to Course / Curriculum -> Cohort**

In `curriculum.py`, add `COURSE_KEY = "filter_course"` and `ACTIVE_COURSE_KEY = "active_course_id"`. Replace the head of `render_curriculum` with:

```python
courses = service.list_courses()
if not courses:
    st.info("No courses available.")
    return

course = st.selectbox(
    "Course / Curriculum",
    courses,
    format_func=lambda item: item.name,
    key=COURSE_KEY,
)
if st.session_state.get(ACTIVE_COURSE_KEY) != course.id:
    st.session_state[ACTIVE_COURSE_KEY] = course.id
    st.session_state[EXPANDED_KEY] = set()
    st.session_state[SELECTED_KEY] = None
    st.session_state.pop(COHORT_KEY, None)

cohorts = service.list_cohorts(course.id)
if not cohorts:
    st.info("No cohorts are linked to this curriculum.")
    return

cohort = st.selectbox(
    "Cohort",
    cohorts,
    format_func=lambda item: item.name,
    key=COHORT_KEY,
)
if st.session_state.get(ACTIVE_COHORT_KEY) != (course.id, cohort.id):
    st.session_state[ACTIVE_COHORT_KEY] = (course.id, cohort.id)
    st.session_state[EXPANDED_KEY] = set()
    st.session_state[SELECTED_KEY] = None
```

Keep the rest of `render_curriculum` (details caption, two columns, `render_tree`, `render_generation_panel`) as-is. In `render_tree`, change the caption to `"Tracks linked to this curriculum (course_contents)."`.

- [ ] **Step 6: Update the AppTest and fake repositories**

In `tests/test_explorer.py`:
- Add `list_courses()` and `list_cohorts(course_id)` to every fake `Repo`.
- Replace `filter_cohort` assertions with a `filter_course` assertion first.
- `test_app_starts_with_the_latest_cohort`: assert `filter_course` is `"MS in Computer Science"` and `filter_cohort` is `"MS-CS Feb 2025"`.
- `test_switching_cohorts_clears_expansion_and_selection`: use `select_index(1)`.
- Add:

```python
def test_switching_courses_filters_cohorts_and_clears_selection():
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app.button(key="tree_track_1").click().run()
    app.button(key="tree_module_1_10").click().run()

    app.selectbox(key="filter_course").select_index(1).run()

    assert list(app.selectbox(key="filter_cohort").options) == ["Web Dev Jan 2025"]
    assert any("Web Development Program" in item.value for item in app.markdown)
    assert "tree_module_1_10" not in [button.key for button in app.button]
    assert any("Select a lesson from the tree." in item.value for item in app.info)
```

- `test_empty_nodes_are_not_rendered`: select course index 1, then cohort index 0, then `tree_track_2`.
- `test_empty_cohorts_are_not_in_the_selector`: assert course 1 cohort options are the two MS-CS cohorts.
- `test_course_and_tracks_render_under_the_cohort`: keep the track/module assertions; the default course is already MS in Computer Science.

- [ ] **Step 7: Run the full suite**

Run: `.venv/Scripts/python.exe -m pytest -q`

Expected: PASS (all tests, including history and generation).

- [ ] **Step 8: Commit**

```bash
git add src/dashboard/repositories/base.py src/dashboard/services/explorer.py \
  src/dashboard/repositories/sample.py src/dashboard/ui/curriculum.py \
  tests/test_sample_repository.py tests/test_explorer.py
git commit -m "Add course-first navigation on sample data"
```

---

## Task 2: Friendly, collision-aware labels

**Files:**
- Modify: `src/dashboard/ui/curriculum.py:69-74,163-180,459-497`
- Test: `tests/test_explorer.py`

**Interfaces:**
- Produces: `_course_labels(courses: list[Course]) -> dict[int, str]` and `_track_labels(tracks: list[Track]) -> dict[int, str]`, both keyed by database ID.
- Consumes: Task 1's widgets and selectors.

- [ ] **Step 1: Write the failing label tests**

```python
def test_unique_track_names_stay_friendly():
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    assert app.button(key="tree_track_1").label == "▸ Data Science"
    assert app.button(key="tree_track_3").label == "▸ Machine Learning"


def test_duplicate_track_names_show_type_and_id():
    def app_fn():
        from dashboard.models import (
            Chapter, Cohort, Course, CurriculumCounts, LessonSummary, Module, Track,
        )
        from dashboard.services.explorer import ExplorerService
        from dashboard.ui.curriculum import render_curriculum

        class Repo:
            def list_courses(self):
                return [Course(id=1, name="Course")]

            def list_cohorts(self, course_id):
                return [Cohort(id="c1", name="Cohort", course_id=course_id)]

            def get_course(self, course_id):
                return Course(id=course_id, name="Course")

            def counts(self):
                return CurriculumCounts(1, 1, 2, 1, 1, 1)

            def list_tracks(self, course_id):
                return [
                    Track(id=60, course_id=course_id, name="AI Engineering",
                          track_type="specialisation"),
                    Track(id=62, course_id=course_id, name="AI Engineering",
                          track_type="specialisation"),
                ]

            def list_modules(self, track_id):
                return [Module(id=1, track_id=track_id, name="Module")]

            def list_chapters(self, module_id):
                return [Chapter(id=1, module_id=module_id, name="Chapter")]

            def list_lessons(self, chapter_id):
                return [LessonSummary(id=1, chapter_id=chapter_id, name="Lesson")]

            def list_lesson_activities(self, lesson_id):
                return []

            def list_journeys_for_track(self, track_id):
                return []

        render_curriculum(ExplorerService(Repo()), provider=None)

    app = AppTest.from_function(app_fn, default_timeout=15).run()
    assert app.button(key="tree_track_60").label.endswith(
        "AI Engineering · specialisation · #60"
    )
    assert app.button(key="tree_track_62").label.endswith(
        "AI Engineering · specialisation · #62"
    )
```

Add a duplicate-course-name test using a fake `list_courses()` returning two `Course(id=..., name="Same")`; assert the `filter_course` options are `["Same · #1", "Same · #2"]`.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_explorer.py -q -k "label"`

Expected: FAIL (labels currently always append type and ID).

- [ ] **Step 3: Implement the label helpers and use them**

```python
from collections import Counter

def _course_labels(courses: list[Course]) -> dict[int, str]:
    counts = Counter(course.name for course in courses)
    return {
        course.id: (
            course.name
            if counts[course.name] == 1
            else f"{course.name} · #{course.id}"
        )
        for course in courses
    }


def _track_labels(tracks: list[Track]) -> dict[int, str]:
    counts = Counter(track.name for track in tracks)
    labels: dict[int, str] = {}
    for track in tracks:
        base = track.name or f"Track #{track.id}"
        if counts[track.name] == 1:
            labels[track.id] = base
            continue
        parts = [base]
        if track.track_type:
            parts.append(track.track_type)
        parts.append(f"#{track.id}")
        labels[track.id] = " · ".join(parts)
    return labels
```

In `render_curriculum`, pass `format_func=lambda item: course_labels[item.id]`. In `render_tree`, compute `track_labels = _track_labels(tracks)` once and use `track_labels[track.id]`.

- [ ] **Step 4: Run the full suite**

Run: `.venv/Scripts/python.exe -m pytest -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/dashboard/ui/curriculum.py tests/test_explorer.py
git commit -m "Disambiguate duplicate course and track names"
```

---

## Task 3: Course-first Metabase repository

**Files:**
- Modify: `src/dashboard/repositories/metabase.py:117-315`
- Test: `tests/test_metabase_repository.py`

**Interfaces:**
- Produces the same public methods as Task 1, backed by live data.
- New snapshot queries (all read-only):
  - `SELECT cohortId, name, courseType, startDate FROM cohort`
  - `SELECT id, cohort_id, cohort_name FROM components_course_cohorts`
  - `SELECT entity_id, component_id FROM user_journeys_components WHERE component_type = 'course.cohort' AND field = 'cohort'`
  - `SELECT user_journey_id, course_content_id FROM user_journeys_learn_content_links`
  - `SELECT id, name, slug, track_order FROM course_contents`
  - `SELECT track_id, course_content_id FROM tracks_learn_content_links`
  - `SELECT id, name, track_type, slug, module_order FROM tracks` (remove `master_track_name`)

- [ ] **Step 1: Rewrite the fake fixture and add failing tests**

In `tests/test_metabase_repository.py`, replace the fixture with a chain that mirrors the verified live shape (fixture IDs are test values, not application constants):

```python
def make_repo():
    responses = {
        "FROM cohort": [
            ["c1", "Cohort A", 33, "data-science", "2025-01-10"],
            ["c2", "Cohort B", 60, "web3", "2025-02-10"],
        ],
        "FROM components_course_cohorts": [
            [1, "c1", "Cohort A"],
            [2, "c2", "Cohort B"],
            [5, "c-missing", "Component Only"],
        ],
        "FROM user_journeys_components": [
            [3, 1],
            [4, 2],
            [5, 5],
        ],
        "FROM user_journeys_learn_content_links": [
            [3, 2],
            [3, 3],
            [4, 3],
            [5, 2],
        ],
        "FROM course_contents": [
            [2, "Content Two", "content-two", "t47\nt44\nt64\nobsolete\nt65\nt66"],
            [3, "Content Three", "content-three", "t70"],
        ],
        "FROM tracks_learn_content_links": [
            [44, 2], [47, 2], [64, 2], [65, 2], [66, 2], [68, 2], [70, 3],
        ],
        "FROM tracks": [
            [33, "AI Engineering", "specialisation", "t33", ""],
            [44, "Frontend Engineering", "foundation", "t44", "m3"],
            [47, "AI Engineering", "specialisation", "t47", "m47"],
            [64, "AI Engineering", "specialisation", "t64", "m64"],
            [65, "Data", "foundation", "t65", "m65"],
            [66, "Agentic", "industry", "t66", "m66"],
            [68, "Unordered Track", "industry", "t68", "m68"],
            [70, "Other Content Track", "foundation", "t70", "m70"],
        ],
        "SELECT id, name, slug, chapter_order FROM course_modules": [
            [3, "Module 3", "m3", "c67"],
            [47, "Module 47", "m47", ""],
            [64, "Module 64", "m64", ""],
            [65, "Module 65", "m65", ""],
            [66, "Module 66", "m66", ""],
            [68, "Module 68", "m68", ""],
            [70, "Module 70", "m70", ""],
            [99, "Unlinked Module", "m99", ""],
        ],
        "FROM course_modules_learn_tracks_links": [
            [3, 44], [47, 47], [64, 64], [65, 65], [66, 66], [68, 68], [70, 70], [99, 33],
        ],
        "FROM learn_chapters_learn_module_links": [
            [67, 3], [470, 47], [640, 64], [650, 65], [660, 66], [680, 68],
            [700, 70], [990, 99],
        ],
        "SELECT DISTINCT l.learn_chapter_id": [
            [67], [470], [640], [650], [660], [680], [700], [990],
        ],
        "FROM learn_chapters WHERE id IN": [
            [67, "JavaScript Fundamentals", "c67", "l47"],
            [470, "Chapter 47", "c47", ""],
            [640, "Chapter 64", "c64", ""],
            [650, "Chapter 65", "c65", ""],
            [660, "Chapter 66", "c66", ""],
            [680, "Chapter 68", "c68", ""],
            [700, "Chapter 70", "c70", ""],
            [990, "Chapter 99", "c99", ""],
        ],
        "COUNT(DISTINCT": [[8]],
        "FROM course_lessons c JOIN": [
            [1000, "Lesson One", "l1"],
        ],
        "FROM course_lessons c WHERE c.id": [
            [1000, "Lesson One", "l1", "### Lesson", "", "", "", "", "", "", "", "", ""]
        ],
        "FROM user_journeys j": [[9001, "dataScience", "pro_live"]],
    }
    client = FakeMetabaseClient(responses)
    return MetabaseCurriculumRepository(client), client
```

Keep the activity/journey tests' markers unique: `"FROM user_journeys j"` must not match `"FROM user_journeys_components"` or `"FROM user_journeys_learn_content_links"`. Put the more specific markers first in the dict if needed.

Add tests:

```python
def test_courses_are_course_contents_not_master_tracks():
    repo, _ = make_repo()
    assert [course.name for course in repo.list_courses()] == [
        "Content Three", "Content Two"
    ]
    assert repo.get_course(2).id == 2


def test_only_tracks_linked_to_the_course_content_are_returned():
    repo, _ = make_repo()
    assert [track.id for track in repo.list_tracks(2)] == [47, 44, 64, 65, 66, 68]
    assert 33 not in [track.id for track in repo.list_tracks(2)]


def test_obsolete_track_order_slugs_are_ignored():
    repo, _ = make_repo()
    assert [track.id for track in repo.list_tracks(2)] == [47, 44, 64, 65, 66, 68]


def test_unlisted_tracks_fall_back_after_ordered_tracks():
    repo, _ = make_repo()
    # 68 has slug t68, which is absent from track_order.
    assert [track.id for track in repo.list_tracks(2)][-1] == 68


def test_duplicate_track_names_keep_distinct_ids():
    repo, _ = make_repo()
    tracks = repo.list_tracks(2)
    assert [track.id for track in tracks if track.name == "AI Engineering"] == [47, 64]


def test_cohorts_come_from_the_journey_component_chain():
    repo, _ = make_repo()
    assert [cohort.name for cohort in repo.list_cohorts(2)] == [
        "Cohort A",
        "Component Only",
    ]
    assert [cohort.name for cohort in repo.list_cohorts(3)] == [
        "Cohort A",
        "Cohort B",
    ]


def test_cohort_linked_to_two_contents_appears_under_both():
    repo, _ = make_repo()
    for course_id in (2, 3):
        cohort = next(
            c for c in repo.list_cohorts(course_id) if c.name == "Cohort A"
        )
        assert cohort.course_id == course_id


def test_component_without_an_rr_cohort_row_keeps_its_component_name():
    repo, _ = make_repo()
    cohort = next(
        c for c in repo.list_cohorts(2) if c.name == "Component Only"
    )
    assert cohort.course_type == ""
    assert cohort.start_date == ""


def test_unknown_course_raises():
    repo, _ = make_repo()
    with pytest.raises(NotFoundError):
        repo.list_cohorts(999)
    with pytest.raises(NotFoundError):
        repo.get_course(999)


def test_tracks_without_a_master_name_are_kept():
    repo, _ = make_repo()
    assert 47 in [track.id for track in repo.list_tracks(2)]
```

Update `test_counts_are_reachable_only` to the new counts for this fixture (compute them from the fixture; assert the exact `CurriculumCounts` tuple). Remove `test_null_master_track_is_excluded` and `test_cohorts_and_masters_are_reachable`; they encode the old grouping.

- [ ] **Step 2: Run the new tests to verify they fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_metabase_repository.py -q`

Expected: FAIL with `unexpected query` or `AttributeError`.

- [ ] **Step 3: Implement the snapshot and methods**

In `_load_snapshot`:
1. Query the new tables. Build `cohort_meta` keyed by `cohortId`; `component_cohort` keyed by component ID; `journey_components`; `journey_contents`; `course_meta` (`id -> (name, slug, track_order)`); `track_slug`; `track_content` (`course_content_id -> set[track_id]`).
2. Compute `_visible_tracks` without the old `master_track_name` condition:

```python
self._visible_tracks = {
    track_id
    for module_id in self._visible_modules
    for track_id in self._module_tracks.get(module_id, set())
}
```

3. Build `course_cohorts: dict[int, dict[str, Cohort]]`: for each journey, for each component, resolve `cohort_id` and name (RR name first, then `cohort_name`, then the UUID); attach it to every content the journey links. Deduplicate by cohort UUID.
4. Build `_course_tracks: dict[int, set[int]]` = linked track IDs intersected with `_visible_tracks`.
5. Build `_courses` only for content IDs that have both a visible linked track and at least one linked cohort. Store `_cohorts_by_course` sorted by name, then `start_date` descending.
6. Compute reachable tracks/modules/chapters and `CurriculumCounts`: `courses=len(self._courses)`, `cohorts=len({c.id for cohorts in self._cohorts_by_course.values() for c in cohorts})`, and the existing reachable counts.

Implement:
```python
def list_courses(self) -> list[Course]:
    return sorted(self._courses.values(), key=lambda course: (course.name, course.id))

def list_cohorts(self, course_id: int) -> list[Cohort]:
    if course_id not in self._courses:
        raise NotFoundError(f"course {course_id} not found")
    return list(self._cohorts_by_course[course_id])

def get_course(self, course_id: int) -> Course:
    try:
        return self._courses[course_id]
    except KeyError:
        raise NotFoundError(f"course {course_id} not found") from None

def list_tracks(self, course_id: int) -> list[Track]:
    if course_id not in self._courses:
        raise NotFoundError(f"course {course_id} not found")
    tracks = [
        Track(
            id=track_id,
            course_id=course_id,
            name=self._track_name.get(track_id, ""),
            track_type=self._track_type.get(track_id, ""),
        )
        for track_id in self._course_tracks.get(course_id, set())
    ]
    return _sort_by_slugs(
        tracks,
        self._course_track_order.get(course_id, ""),
        lambda track: self._track_slug.get(track.id, ""),
        lambda track: track.name,
        lambda track: track.id,
    )
```

Remove `_track_master`, `_track_master_raw`, `_visible_masters`, and `_reachable_masters`. Keep `list_modules`, `list_chapters`, `list_lessons`, activities, and journeys unchanged.

- [ ] **Step 4: Run the repository tests**

Run: `.venv/Scripts/python.exe -m pytest tests/test_metabase_repository.py -q`

Expected: PASS.

- [ ] **Step 5: Run the full suite**

Run: `.venv/Scripts/python.exe -m pytest -q`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/dashboard/repositories/metabase.py tests/test_metabase_repository.py
git commit -m "Drive navigation from course contents and journeys"
```

---

## Task 4: Live verification and decision log

**Files:**
- Modify: `notes.md`
- Temporary (not committed): a read-only verification script outside the repository.

**Interfaces:**
- Consumes: Task 3's live repository.

- [ ] **Step 1: Verify the live track set independently**

Using the project `.venv` and `.env` (never print secrets), run a read-only script that:
1. Queries `components_course_cohorts` for `Cohort DS2609A`, follows `user_journeys_components` -> `user_journeys_learn_content_links`, and prints the content ID.
2. Queries `tracks_learn_content_links` for that content ID independently.
3. Builds `MetabaseCurriculumRepository` and calls `list_courses()`, `list_cohorts(course_id)`, `list_tracks(course_id)`.
4. Asserts the repository's track IDs equal the independent SQL set: `{75, 76, 77, 79}`, and that `{33, 57, 60, 62}` is absent.

Expected output: content 34; SQL set `{75, 76, 77, 79}`; repository set `{75, 76, 77, 79}`; old master group excluded.

- [ ] **Step 2: Run an AppTest smoke test against live data**

Set the environment from `.env`, run `AppTest.from_file("app.py")`, and assert:
- no exception;
- `filter_course` has more than one option;
- selecting the course containing content 34 and then the cohort `Cohort DS2609A` renders tracks 75, 76, 77, and 79 and not 33/57/60/62;
- selecting a lesson fills `Generate Content for Lesson`.

If the live run is unavailable, record that and rely on the unit tests; do not claim success.

- [ ] **Step 3: Update `notes.md`**

Add decision D-020: course-first navigation is backed by `course_contents`, cohorts come from `components_course_cohorts` via `user_journeys_components`, and tracks come from `tracks_learn_content_links`; `master_track_name` grouping is removed. Record the verified DS2609A evidence (component 891 -> journey 33 -> content 34 -> tracks 75/76/77/79) and the four false tracks (33/57/60/62). Add a learning-log entry: "A derived grouping can silently replace the real link chain; verify against the link table."

- [ ] **Step 4: Run the full suite one final time**

Run: `.venv/Scripts/python.exe -m pytest -q`

Expected: all tests pass.

- [ ] **Step 5: Commit the notes**

```bash
git add notes.md
git commit -m "Record the course-first navigation decision and evidence"
```
