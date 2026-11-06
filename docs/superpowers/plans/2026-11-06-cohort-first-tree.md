# Cohort-First Curriculum Tree Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the track-first cascade with a cohort-first, lazily loaded curriculum tree from cohort to lesson, keeping the existing lesson-level generation panel.

**Architecture:** Add `Cohort` and `Course` to the domain and repository contract, make a cohort resolve to exactly one course, and render `Course -> Tracks -> Modules -> Chapters -> Lessons` as a pure-Streamlit tree. Only the opened branch is fetched. Selecting a lesson puts a `LessonPath` in session state and feeds the existing generation panel.

**Tech Stack:** Python 3.12, Streamlit 1.66.1, pytest 8, dataclasses. No new dependencies.

**Spec:** `docs/superpowers/specs/2026-11-05-cohort-first-tree-design.md`

> **Amendment 2026-11-06:** the user required empty nodes to be hidden.
> D-018 supersedes Task 5's per-node empty-state messages and tests. The tree
> now hides empty cohorts, courses, tracks, modules, chapters, and lessons;
> a lesson is usable when it has Markdown, a source link, or a linked
> activity. The empty-state steps below are historical.

## Global Constraints

- Source databases are read-only. This plan does not connect to a database.
- No new dependencies. Streamlit only.
- No secrets, student data, emails, or enrollment/progress data in code, logs, or commits.
- Cohort and course names are UI context only. Do not change `prompts/lesson_v1.md`, `generate_lesson`'s signature, or the prompt version.
- Streamlit 1.40+ is required. Verified on 1.66.1: `st.button(icon=":material/folder:")`, `st.rerun()` under `AppTest`, and `AppTest.from_function`.
- Every command runs from `C:\Users\kamra\orca\workspaces\AgenticAI_Content_dashboard\Project_setup`. Do not `cd` to the original repository root.
- Tests: `.venv/Scripts/python.exe -m pytest -q`.
- Commit after each task. Tell the user what is being committed before committing.
- Update `notes.md` when a decision or verified fact changes.
- Never claim success without showing the test output.

## Review Focus

These are the conditions most likely to break the feature even when the happy path works. Each is pinned to a task's tests.

1. A cohort whose `course_id` is null (3% of real cohorts) must show "This cohort has no course." and never raise.
2. A course, track, module, or chapter with no children must show an explicit empty message, not a blank pane or a crash.
3. Switching cohorts after expanding a branch and selecting a lesson must clear both; a lesson from the old course must never remain in the panel.
4. Duplicate ids and orphaned course/track links in fixture data must fail at repository load with a named error, never surface as a render-time `KeyError`.
5. A collapsed branch must make no repository call for its children; only opened levels load.

## File Structure

- Modify: `src/dashboard/models.py` — `Cohort`, `Course`, `Track.course_id`, `LessonPath`, `CurriculumCounts`.
- Modify: `src/dashboard/repositories/base.py` — cohort/course repository contract.
- Modify: `src/dashboard/repositories/sample.py` — index, validate, and list cohorts/courses.
- Modify: `data/sample_curriculum.json` — courses, cohorts, track course ids, empty branches.
- Modify: `src/dashboard/services/explorer.py` — cohort/course lookups and breadcrumb.
- Create: `src/dashboard/services/tree.py` — `TreeLoader`, the lazy branch seam.
- Create: `src/dashboard/ui/__init__.py` — package marker.
- Create: `src/dashboard/ui/curriculum.py` — cohort selector, tree, generation panel.
- Modify: `app.py` — thin entry point.
- Modify: `tests/test_sample_repository.py`, `tests/test_explorer.py`.
- Create: `tests/test_tree_loader.py`.
- Modify: `notes.md`.

---

### Task 1: Cohort and course domain and sample repository

**Files:**
- Modify: `src/dashboard/models.py`
- Modify: `src/dashboard/repositories/base.py`
- Modify: `src/dashboard/repositories/sample.py`
- Modify: `data/sample_curriculum.json`
- Modify: `tests/test_sample_repository.py`
- Modify: `tests/test_explorer.py` (fixture-dependent assertions only)
- Modify: `app.py` (header caption only)

**Interfaces:**
- Produces:
  - `Course(id: int, name: str)`
  - `Cohort(id: str, name: str, course_id: int | None, course_type: str = "", start_date: str = "")`
  - `Track(id: int, course_id: int, name: str)`
  - `LessonPath(cohort, course, track, module, chapter, lesson)`
  - `CurriculumCounts(cohorts, courses, tracks, modules, chapters, lessons)`
  - `CurriculumRepository.list_cohorts() -> list[Cohort]`
  - `CurriculumRepository.get_course(course_id: int) -> Course`
  - `CurriculumRepository.list_tracks(course_id: int | None = None) -> list[Track]` (temporary optional keeps the old app green; Task 4 makes it required)

- [ ] **Step 1: Add the failing repository tests**

Append to `tests/test_sample_repository.py`, and replace `test_tracks_are_sorted_by_name` with `test_tracks_are_scoped_to_their_course`:

```python
def test_tracks_are_scoped_to_their_course(repo):
    assert [track.name for track in repo.list_tracks(1)] == [
        "Data Science",
        "Empty Track",
        "Machine Learning",
    ]
    assert [track.name for track in repo.list_tracks(2)] == ["Web Development"]
    assert repo.list_tracks(3) == []


def test_cohorts_are_sorted_by_start_date_then_name(repo):
    assert [cohort.name for cohort in repo.list_cohorts()] == [
        "MS-CS Feb 2025",
        "MS-CS Jan 2025",
        "Web Dev Jan 2025",
        "Legacy Cohort",
        "Empty Batch",
    ]


def test_get_course_returns_the_course(repo):
    assert repo.get_course(1).name == "MS in Computer Science"


def test_unknown_course_raises(repo):
    with pytest.raises(NotFoundError):
        repo.get_course(999)
    with pytest.raises(NotFoundError):
        repo.list_tracks(999)


def test_cohort_without_a_course_is_allowed(repo):
    legacy = next(cohort for cohort in repo.list_cohorts() if cohort.name == "Legacy Cohort")
    assert legacy.course_id is None


def test_track_with_missing_course_is_rejected():
    data = {
        "courses": [{"id": 1, "name": "Course"}],
        "cohorts": [],
        "tracks": [{"id": 1, "course_id": 404, "name": "Orphan"}],
        "modules": [],
        "chapters": [],
        "lessons": [],
        "journeys": [],
    }
    with pytest.raises(ValueError, match="missing course"):
        SampleCurriculumRepository(data)


def test_cohort_with_missing_course_is_rejected():
    data = {
        "courses": [{"id": 1, "name": "Course"}],
        "cohorts": [{"id": "c1", "name": "Cohort", "course_id": 404}],
        "tracks": [],
        "modules": [],
        "chapters": [],
        "lessons": [],
        "journeys": [],
    }
    with pytest.raises(ValueError, match="missing course"):
        SampleCurriculumRepository(data)


def test_duplicate_cohort_ids_are_rejected():
    data = {
        "courses": [{"id": 1, "name": "Course"}],
        "cohorts": [
            {"id": "c1", "name": "First", "course_id": 1},
            {"id": "c1", "name": "Second", "course_id": 1},
        ],
        "tracks": [],
        "modules": [],
        "chapters": [],
        "lessons": [],
        "journeys": [],
    }
    with pytest.raises(ValueError, match="duplicate id"):
        SampleCurriculumRepository(data)
```

Also update the three inline data dicts in this file:

- `test_track_without_journeys_returns_empty_list`: add `"courses": [{"id": 1, "name": "Course"}]`, `"cohorts": []`, and change the track to `{"id": 1, "course_id": 1, "name": "Empty Track"}`.
- `test_broken_foreign_key_is_rejected`: add the same `courses` and `cohorts` keys and `"course_id": 1` on the track.
- `test_duplicate_ids_are_rejected`: add the same `courses` and `cohorts` keys and `"course_id": 1` on both duplicate tracks.

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_sample_repository.py -q`

Expected: failures for missing `list_cohorts`, `get_course`, the new `list_tracks` argument, and the missing `Course` model.

- [ ] **Step 3: Add the models**

In `src/dashboard/models.py`, update the module docstring to describe
`Cohort -> Course -> Track -> Module -> Chapter -> Lesson`. Then add, before
`Track`:

```python
@dataclass(frozen=True)
class Course:
    id: int
    name: str


@dataclass(frozen=True)
class Cohort:
    id: str
    name: str
    course_id: int | None
    course_type: str = ""
    start_date: str = ""
```

Change `Track` to:

```python
@dataclass(frozen=True)
class Track:
    id: int
    course_id: int
    name: str
```

Add after `LessonSummary` (or after `Journey`):

```python
@dataclass(frozen=True)
class LessonPath:
    cohort: Cohort
    course: Course
    track: Track
    module: Module
    chapter: Chapter
    lesson: LessonSummary
```

Change `CurriculumCounts` to:

```python
@dataclass(frozen=True)
class CurriculumCounts:
    cohorts: int
    courses: int
    tracks: int
    modules: int
    chapters: int
    lessons: int
```

- [ ] **Step 4: Update the fixture**

In `data/sample_curriculum.json`, add `courses` and `cohorts`, add `course_id` to every track, add track 4, module 12, module 21, chapter 120, chapter 201, and lesson 1200.

The resulting fixture values are:

```json
"courses": [
  {"id": 1, "name": "MS in Computer Science"},
  {"id": 2, "name": "Web Development Program"},
  {"id": 3, "name": "Empty Program"}
],
"cohorts": [
  {"id": "C-2025-01", "name": "MS-CS Jan 2025", "course_id": 1,
   "course_type": "data-science", "start_date": "2025-01-06"},
  {"id": "C-2025-02", "name": "MS-CS Feb 2025", "course_id": 1,
   "course_type": "data-science", "start_date": "2025-02-03"},
  {"id": "C-2025-03", "name": "Web Dev Jan 2025", "course_id": 2,
   "course_type": "web3", "start_date": "2025-01-06"},
  {"id": "C-2024-12", "name": "Legacy Cohort", "course_id": null,
   "course_type": "", "start_date": "2024-12-01"},
  {"id": "C-2024-11", "name": "Empty Batch", "course_id": 3,
   "course_type": "", "start_date": "2024-11-01"}
],
"tracks": [
  {"id": 1, "course_id": 1, "name": "Data Science"},
  {"id": 2, "course_id": 2, "name": "Web Development"},
  {"id": 3, "course_id": 1, "name": "Machine Learning"},
  {"id": 4, "course_id": 1, "name": "Empty Track"}
]
```

Add to `modules`: `{"id": 12, "track_id": 3, "name": "ML Foundations", "position": 1}` and `{"id": 21, "track_id": 2, "name": "Empty Module", "position": 2}`.

Add to `chapters`: `{"id": 120, "module_id": 12, "name": "ML Basics", "position": 1}` and `{"id": 201, "module_id": 20, "name": "Empty Chapter", "position": 2}`.

Add to `lessons`: `{"id": 1200, "chapter_id": 120, "name": "What is Machine Learning?", "slug": "what-is-machine-learning", "position": 1, "content": "### Machine Learning\n\nMachine learning learns patterns from data."}`.

Keep the `_note` warning that the fixture is synthetic.

- [ ] **Step 5: Implement the sample repository**

In `src/dashboard/repositories/sample.py`:

- Import `Cohort` and `Course`.
- In `__init__`, index `courses` and `cohorts` before validating, and build `_tracks_by_course`:

```python
self._courses = self._index(data.get("courses", []), "courses", Course)
self._cohorts = self._index(data.get("cohorts", []), "cohorts", Cohort)
...
self._tracks_by_course: dict[int, list[Track]] = {}
for track in self._tracks.values():
    self._tracks_by_course.setdefault(track.course_id, []).append(track)
```

- In `_validate_links`, before the module check, add:

```python
for track in self._tracks.values():
    if track.course_id not in self._courses:
        raise ValueError(
            f"track {track.id} references missing course {track.course_id}"
        )
for cohort in self._cohorts.values():
    if cohort.course_id is not None and cohort.course_id not in self._courses:
        raise ValueError(
            f"cohort {cohort.id} references missing course {cohort.course_id}"
        )
```

- Replace `list_tracks` with:

```python
def list_tracks(self, course_id: int | None = None) -> list[Track]:
    if course_id is None:
        return sorted(self._tracks.values(), key=lambda track: track.name)
    if course_id not in self._courses:
        raise NotFoundError(f"course {course_id} not found")
    return sorted(
        self._tracks_by_course.get(course_id, []),
        key=lambda track: track.name,
    )
```

- Add:

```python
def list_cohorts(self) -> list[Cohort]:
    by_name = sorted(self._cohorts.values(), key=lambda cohort: cohort.name)
    return sorted(by_name, key=lambda cohort: cohort.start_date, reverse=True)


def get_course(self, course_id: int) -> Course:
    try:
        return self._courses[course_id]
    except KeyError:
        raise NotFoundError(f"course {course_id} not found") from None
```

- Extend `counts`:

```python
return CurriculumCounts(
    cohorts=len(self._cohorts),
    courses=len(self._courses),
    tracks=len(self._tracks),
    modules=len(self._modules),
    chapters=len(self._chapters),
    lessons=len(self._lessons),
)
```

- [ ] **Step 6: Update the protocol**

In `src/dashboard/repositories/base.py`, import `Cohort` and `Course`, and add:

```python
def list_cohorts(self) -> list[Cohort]: ...

def get_course(self, course_id: int) -> Course: ...

def list_tracks(self, course_id: int | None = None) -> list[Track]: ...
```

Remove the old `list_tracks(self) -> list[Track]` line.

- [ ] **Step 7: Update the header caption and fixture-dependent tests**

In `app.py`, change the counts caption to:

```python
st.caption(
    f"Sample data: {counts.cohorts} cohorts · {counts.courses} courses · "
    f"{counts.tracks} tracks · {counts.modules} modules · "
    f"{counts.chapters} chapters · {counts.lessons} lessons"
)
```

In `tests/test_explorer.py`, update only these assertions:

- `test_service_lists_tracks` → expect `["Data Science", "Empty Track", "Machine Learning", "Web Development"]`.
- `test_counts_come_from_one_repository_call` → `(counts.cohorts, counts.courses, counts.tracks, counts.modules, counts.chapters, counts.lessons) == (5, 3, 4, 5, 6, 8)`.
- `test_app_starts_without_exception` → assert `"5 cohorts"` and `"8 lessons"` appear in captions.

- [ ] **Step 8: Run the repository and explorer tests**

Run: `.venv/Scripts/python.exe -m pytest tests/test_sample_repository.py tests/test_explorer.py -q`

Expected: PASS.

- [ ] **Step 9: Run the full suite**

Run: `.venv/Scripts/python.exe -m pytest -q`

Expected: PASS. The old cascade still works because `list_tracks()` with no argument returns all tracks.

- [ ] **Step 10: Commit**

```bash
git add src/dashboard/models.py src/dashboard/repositories/base.py \
  src/dashboard/repositories/sample.py data/sample_curriculum.json \
  tests/test_sample_repository.py tests/test_explorer.py app.py
git commit -m "Add cohort and course models with sample data"
```

---

### Task 2: Explorer service cohort and course lookups

**Files:**
- Modify: `src/dashboard/services/explorer.py`
- Modify: `app.py` (breadcrumb call only)
- Modify: `tests/test_explorer.py`

**Interfaces:**
- Consumes: Task 1's `Cohort`, `Course`, `list_cohorts`, `get_course`, `list_tracks(course_id)`.
- Produces:
  - `ExplorerService.list_cohorts() -> list[Cohort]`
  - `ExplorerService.get_course(course_id: int) -> Course`
  - `ExplorerService.list_tracks(course_id: int | None = None) -> list[Track]`
  - `ExplorerService.breadcrumb(cohort=None, course=None, track=None, module=None, chapter=None) -> str`

- [ ] **Step 1: Write the failing service tests**

In `tests/test_explorer.py`, replace `test_service_lists_tracks` with:

```python
def test_service_lists_cohorts(service):
    assert [cohort.name for cohort in service.list_cohorts()] == [
        "MS-CS Feb 2025",
        "MS-CS Jan 2025",
        "Web Dev Jan 2025",
        "Legacy Cohort",
        "Empty Batch",
    ]


def test_service_resolves_the_cohort_course(service):
    cohort = service.list_cohorts()[0]
    assert service.get_course(cohort.course_id).name == "MS in Computer Science"


def test_service_lists_tracks_for_a_course(service):
    course = service.get_course(1)
    assert [track.name for track in service.list_tracks(course.id)] == [
        "Data Science",
        "Empty Track",
        "Machine Learning",
    ]
```

Update `test_service_walks_the_hierarchy`:

```python
def test_service_walks_the_hierarchy(service):
    cohort = service.list_cohorts()[0]
    course = service.get_course(cohort.course_id)
    track = service.list_tracks(course.id)[0]
    module = service.list_modules(track.id)[0]
    chapter = service.list_chapters(module.id)[0]
    lesson = service.list_lessons(chapter.id)[0]

    assert course.name == "MS in Computer Science"
    assert track.name == "Data Science"
    assert module.name == "Python Foundations"
    assert chapter.name == "Python Basics"
    assert lesson.name == "Python Basics Review"
```

Replace `test_breadcrumb_omits_missing_levels`:

```python
def test_breadcrumb_omits_missing_levels(service):
    cohort = service.list_cohorts()[0]
    course = service.get_course(cohort.course_id)
    track = service.list_tracks(course.id)[0]
    module = service.list_modules(track.id)[0]
    chapter = service.list_chapters(module.id)[0]

    assert service.breadcrumb(
        cohort=cohort, course=course, track=track
    ) == "MS-CS Feb 2025 / MS in Computer Science / Data Science"
    assert service.breadcrumb(
        track=track, module=module, chapter=chapter
    ) == "Data Science / Python Foundations / Python Basics"
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_explorer.py -q`

Expected: FAIL for missing `list_cohorts`, `get_course`, and the new `breadcrumb` keyword arguments.

- [ ] **Step 3: Implement the service methods**

In `src/dashboard/services/explorer.py`, import `Cohort` and `Course`, and add:

```python
def list_cohorts(self) -> list[Cohort]:
    return self._repo.list_cohorts()

def get_course(self, course_id: int) -> Course:
    return self._repo.get_course(course_id)

def list_tracks(self, course_id: int | None = None) -> list[Track]:
    return self._repo.list_tracks(course_id)
```

Replace `breadcrumb` with:

```python
@staticmethod
def breadcrumb(
    cohort: Cohort | None = None,
    course: Course | None = None,
    track: Track | None = None,
    module: Module | None = None,
    chapter: Chapter | None = None,
) -> str:
    parts = [
        entity.name
        for entity in (cohort, course, track, module, chapter)
        if entity is not None
    ]
    return " / ".join(parts)
```

- [ ] **Step 4: Update the old app's breadcrumb call**

In `app.py`, change:

```python
st.caption(service.breadcrumb(track, module, chapter))
```

to:

```python
st.caption(service.breadcrumb(track=track, module=module, chapter=chapter))
```

- [ ] **Step 5: Run the service tests**

Run: `.venv/Scripts/python.exe -m pytest tests/test_explorer.py -q`

Expected: PASS. The old cascade still renders through the no-argument `list_tracks()`.

- [ ] **Step 6: Commit**

```bash
git add src/dashboard/services/explorer.py tests/test_explorer.py app.py
git commit -m "Scope the explorer service to cohorts and courses"
```

---

### Task 3: Lazy tree branch loader

**Files:**
- Create: `src/dashboard/services/tree.py`
- Create: `tests/test_tree_loader.py`

**Interfaces:**
- Consumes: `ExplorerService`, `Track`, `Module`, `Chapter`, `LessonSummary`.
- Produces: `TreeLoader(service).tracks(course_id)`, `.modules(track_id, expanded)`, `.chapters(module_id, expanded)`, `.lessons(chapter_id, expanded)`. Node keys are `"track:<id>"`, `"module:<id>"`, `"chapter:<id>"`.

- [ ] **Step 1: Write the failing lazy-loading tests**

Create `tests/test_tree_loader.py`:

```python
from pathlib import Path

from dashboard.repositories.sample import SampleCurriculumRepository
from dashboard.services.explorer import ExplorerService
from dashboard.services.tree import TreeLoader

SAMPLE = Path(__file__).parents[1] / "data" / "sample_curriculum.json"


class CountingRepository:
    def __init__(self, inner):
        self.inner = inner
        self.calls = []

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def list_modules(self, track_id):
        self.calls.append(("modules", track_id))
        return self.inner.list_modules(track_id)

    def list_chapters(self, module_id):
        self.calls.append(("chapters", module_id))
        return self.inner.list_chapters(module_id)

    def list_lessons(self, chapter_id):
        self.calls.append(("lessons", chapter_id))
        return self.inner.list_lessons(chapter_id)


def make_loader():
    repo = CountingRepository(SampleCurriculumRepository.from_file(SAMPLE))
    return TreeLoader(ExplorerService(repo)), repo


def test_collapsed_track_does_not_fetch_modules():
    loader, repo = make_loader()
    assert loader.modules(1, expanded=set()) == []
    assert repo.calls == []


def test_open_track_fetches_modules():
    loader, repo = make_loader()
    assert [module.name for module in loader.modules(1, {"track:1"})] == [
        "Python Foundations",
        "Statistics",
    ]
    assert repo.calls == [("modules", 1)]


def test_collapsed_module_does_not_fetch_chapters():
    loader, repo = make_loader()
    assert loader.chapters(10, expanded=set()) == []
    assert repo.calls == []


def test_open_module_fetches_chapters():
    loader, repo = make_loader()
    assert [chapter.name for chapter in loader.chapters(10, {"module:10"})] == [
        "Python Basics",
        "Advanced Python",
    ]
    assert repo.calls == [("chapters", 10)]


def test_collapsed_chapter_does_not_fetch_lessons():
    loader, repo = make_loader()
    assert loader.lessons(101, expanded=set()) == []
    assert repo.calls == []


def test_open_chapter_fetches_lessons():
    loader, repo = make_loader()
    assert [lesson.name for lesson in loader.lessons(101, {"chapter:101"})] == [
        "Python Basics Review",
        "Loops and Conditionals",
    ]
    assert repo.calls == [("lessons", 101)]
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_tree_loader.py -q`

Expected: `ModuleNotFoundError: No module named 'dashboard.services.tree'`.

- [ ] **Step 3: Implement `TreeLoader`**

Create `src/dashboard/services/tree.py`:

```python
"""Lazy branch loading for the curriculum tree.

The UI calls one method per level. A level returns children only when its
parent node is open, so collapsed branches never touch the repository.
"""

from __future__ import annotations

from dashboard.models import Chapter, LessonSummary, Module, Track
from dashboard.services.explorer import ExplorerService


class TreeLoader:
    def __init__(self, service: ExplorerService) -> None:
        self._service = service

    def tracks(self, course_id: int) -> list[Track]:
        return self._service.list_tracks(course_id)

    def modules(self, track_id: int, expanded: set[str]) -> list[Module]:
        if f"track:{track_id}" not in expanded:
            return []
        return self._service.list_modules(track_id)

    def chapters(self, module_id: int, expanded: set[str]) -> list[Chapter]:
        if f"module:{module_id}" not in expanded:
            return []
        return self._service.list_chapters(module_id)

    def lessons(self, chapter_id: int, expanded: set[str]) -> list[LessonSummary]:
        if f"chapter:{chapter_id}" not in expanded:
            return []
        return self._service.list_lessons(chapter_id)
```

- [ ] **Step 4: Run the tests**

Run: `.venv/Scripts/python.exe -m pytest tests/test_tree_loader.py -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/dashboard/services/tree.py tests/test_tree_loader.py
git commit -m "Add lazy tree branch loader"
```

---

### Task 4: Cohort-first tree and generation panel

**Files:**
- Create: `src/dashboard/ui/__init__.py`
- Create: `src/dashboard/ui/curriculum.py`
- Modify: `app.py`
- Modify: `src/dashboard/repositories/base.py`, `src/dashboard/repositories/sample.py`, `src/dashboard/services/explorer.py` (tighten `list_tracks`)
- Modify: `tests/test_explorer.py` (AppTest tests)

**Interfaces:**
- Consumes: `ExplorerService`, `TreeLoader`, `LessonPath`, `AIProvider`, `generate_lesson`, `GenerationError`.
- Produces:
  - `COHORT_KEY = "filter_cohort"`
  - `EXPANDED_KEY = "expanded_nodes"`
  - `SELECTED_KEY = "selected_lesson_path"`
  - `ACTIVE_COHORT_KEY = "active_cohort_id"`
  - `render_curriculum(service: ExplorerService, provider: AIProvider | None) -> None`
  - `render_tree(service: ExplorerService, loader: TreeLoader, cohort: Cohort) -> None`
  - `render_generation_panel(service, provider, path: LessonPath | None) -> None`

- [ ] **Step 1: Write the failing AppTest tests**

In `tests/test_explorer.py`, replace `test_app_starts_without_exception`, `test_filters_cascade_from_track_to_chapter`, `test_lessons_list_is_scoped_to_the_chapter`, and `test_generation_controls_exist_and_export_is_disabled` with:

```python
def test_app_starts_with_the_latest_cohort():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    assert not app.exception
    assert app.title[0].value == "Program Internal Dashboard"
    assert app.sidebar.radio(key="nav").value == "Curriculum"
    assert app.selectbox(key="filter_cohort").value.name == "MS-CS Feb 2025"
    assert any("5 cohorts" in caption.value for caption in app.caption)
    assert any("8 lessons" in caption.value for caption in app.caption)


def test_course_and_tracks_render_under_the_cohort():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    assert any("MS in Computer Science" in item.value for item in app.markdown)
    assert "Data Science" in app.button(key="tree_track_1").label
    assert "Machine Learning" in app.button(key="tree_track_3").label
    assert "Empty Track" in app.button(key="tree_track_4").label
    assert "tree_module_10" not in [button.key for button in app.button]


def test_expanding_track_module_chapter_reveals_lessons():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    app.button(key="tree_track_1").click().run()
    assert "Python Foundations" in app.button(key="tree_module_10").label
    assert "Statistics" in app.button(key="tree_module_11").label

    app.button(key="tree_module_10").click().run()
    assert "Python Basics" in app.button(key="tree_chapter_101").label
    assert "Advanced Python" in app.button(key="tree_chapter_100").label

    app.button(key="tree_chapter_101").click().run()
    assert app.button(key="tree_lesson_1010").label == "Python Basics Review"
    assert app.button(key="tree_lesson_1011").label == "Loops and Conditionals"


def test_selecting_a_lesson_fills_the_generation_panel():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    app.button(key="tree_track_1").click().run()
    app.button(key="tree_module_10").click().run()
    app.button(key="tree_chapter_101").click().run()
    app.button(key="tree_lesson_1010").click().run()

    assert any("Python Basics Review" in item.value for item in app.markdown)
    assert any(
        "MS-CS Feb 2025 / MS in Computer Science / Data Science / "
        "Python Foundations / Python Basics" in caption.value
        for caption in app.caption
    )
    assert app.checkbox(key="option_html").value is True
    assert app.button(key="generate_button").label == "Generate Content"
    assert app.button(key="download_html_button").disabled is True


def test_no_lesson_selected_keeps_the_panel_empty():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    assert any("Select a lesson from the tree." in item.value for item in app.info)
    assert "option_html" not in [checkbox.key for checkbox in app.checkbox]


def test_switching_cohorts_clears_expansion_and_selection():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    app.button(key="tree_track_1").click().run()
    app.button(key="tree_module_10").click().run()
    app.button(key="tree_chapter_101").click().run()
    app.button(key="tree_lesson_1010").click().run()

    app.selectbox(key="filter_cohort").select_index(2).run()

    assert any("Web Development Program" in item.value for item in app.markdown)
    assert "tree_module_10" not in [button.key for button in app.button]
    assert any("Select a lesson from the tree." in item.value for item in app.info)
```

Keep `test_journeys_for_track_returns_derived_matches` and `test_history_page_is_an_honest_placeholder`.

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_explorer.py -q`

Expected: failures because `filter_cohort`, the tree buttons, and the new panel do not exist.

- [ ] **Step 3: Create the UI module**

Create `src/dashboard/ui/__init__.py` (empty).

Create `src/dashboard/ui/curriculum.py` with these imports and constants:

```python
"""Cohort-first curriculum page.

The tree is built from buttons. Expansion and selection live in session state.
Only open branches are fetched, through TreeLoader.
"""

from __future__ import annotations

import streamlit as st
import streamlit.components.v1 as components

from dashboard.ai.provider import AIProvider
from dashboard.models import (
    Chapter,
    Cohort,
    Course,
    LessonPath,
    LessonSummary,
    Module,
    Track,
)
from dashboard.services.explorer import ExplorerService
from dashboard.services.lesson_generator import GenerationError, generate_lesson
from dashboard.services.tree import TreeLoader

COHORT_KEY = "filter_cohort"
EXPANDED_KEY = "expanded_nodes"
SELECTED_KEY = "selected_lesson_path"
ACTIVE_COHORT_KEY = "active_cohort_id"
```

Implement the row helpers:

```python
def _indented_button(
    depth: int,
    key: str,
    label: str,
    *,
    icon: str,
    primary: bool = False,
) -> bool:
    widths = ([depth * 0.6, 10 - depth * 0.6] if depth else None)
    if widths is None:
        return st.button(
            label,
            key=key,
            icon=icon,
            type="primary" if primary else "secondary",
            use_container_width=True,
        )
    _, content = st.columns(widths)
    with content:
        return st.button(
            label,
            key=key,
            icon=icon,
            type="primary" if primary else "secondary",
            use_container_width=True,
        )


def _toggle_row(depth: int, node: str, key: str, label: str) -> bool:
    expanded = set(st.session_state.get(EXPANDED_KEY, set()))
    is_open = node in expanded
    arrow = "▾" if is_open else "▸"
    clicked = _indented_button(
        depth,
        key,
        f"{arrow} {label}",
        icon=":material/folder_open:" if is_open else ":material/folder:",
    )
    if clicked:
        if is_open:
            expanded.discard(node)
        else:
            expanded.add(node)
        st.session_state[EXPANDED_KEY] = expanded
        st.rerun()
    return is_open


def _lesson_row(
    cohort: Cohort,
    course: Course,
    track: Track,
    module: Module,
    chapter: Chapter,
    lesson: LessonSummary,
) -> None:
    selected = st.session_state.get(SELECTED_KEY)
    is_selected = selected is not None and selected.lesson.id == lesson.id
    clicked = _indented_button(
        4,
        f"tree_lesson_{lesson.id}",
        lesson.name,
        icon=":material/description:",
        primary=is_selected,
    )
    if clicked:
        st.session_state[SELECTED_KEY] = LessonPath(
            cohort=cohort,
            course=course,
            track=track,
            module=module,
            chapter=chapter,
            lesson=lesson,
        )
        st.rerun()
```

Implement the tree:

```python
def render_tree(
    service: ExplorerService, loader: TreeLoader, cohort: Cohort
) -> None:
    if cohort.course_id is None:
        return

    course = service.get_course(cohort.course_id)
    st.markdown(f"**📁 {course.name}**")
    st.caption("Tracks grouped by the course's programme (derived).")

    expanded = st.session_state.get(EXPANDED_KEY, set())
    tracks = loader.tracks(course.id)

    for track in tracks:
        if not _toggle_row(
            1, f"track:{track.id}", f"tree_track_{track.id}", track.name
        ):
            continue

        modules = loader.modules(track.id, expanded)
        for module in modules:
            if not _toggle_row(
                2, f"module:{module.id}", f"tree_module_{module.id}", module.name
            ):
                continue

            chapters = loader.chapters(module.id, expanded)
            for chapter in chapters:
                if not _toggle_row(
                    3,
                    f"chapter:{chapter.id}",
                    f"tree_chapter_{chapter.id}",
                    chapter.name,
                ):
                    continue

                lessons = loader.lessons(chapter.id, expanded)
                for lesson in lessons:
                    _lesson_row(
                        cohort, course, track, module, chapter, lesson
                    )

        journeys = service.journeys_for_track(track.id)
        if journeys:
            st.caption(
                "Journeys (derived from lesson links): "
                + " · ".join(journey.name for journey in journeys)
            )
```

Move the existing generation panel from `app.py` into this module, renamed and adapted:

```python
def render_generation_panel(
    service: ExplorerService,
    provider: AIProvider | None,
    path: LessonPath | None,
) -> None:
    st.subheader("Generate Content for Lesson")

    if path is None:
        st.info("Select a lesson from the tree.")
        return

    lesson = path.lesson
    with st.container(border=True):
        st.markdown(f"**{lesson.name}**")
        st.caption(
            service.breadcrumb(
                cohort=path.cohort,
                course=path.course,
                track=path.track,
                module=path.module,
                chapter=path.chapter,
            )
        )

    # Copy the existing checkboxes, question count, difficulty, Generate button,
    # and Original/Generated HTML/Generated Quiz tabs from the old app.py.
    # Replace uses of `lesson` (an object with .id) with `path.lesson`;
    # pass track/module/chapter names from `path` to generate_lesson.
```

The generation call becomes:

```python
result = generate_lesson(
    provider,
    service.get_lesson(lesson.id),
    track_name=path.track.name,
    module_name=path.module.name,
    chapter_name=path.chapter.name,
)
```

The generated-output guard becomes `generated["lesson_id"] == lesson.id`, and `content = service.get_lesson(lesson.id).content`.

Add the page function:

```python
def render_curriculum(
    service: ExplorerService, provider: AIProvider | None
) -> None:
    cohorts = service.list_cohorts()
    if not cohorts:
        st.info("No cohorts available.")
        return

    cohort = st.selectbox(
        "Cohort",
        cohorts,
        format_func=lambda item: item.name,
        key=COHORT_KEY,
    )
    if st.session_state.get(ACTIVE_COHORT_KEY) != cohort.id:
        st.session_state[ACTIVE_COHORT_KEY] = cohort.id
        st.session_state[EXPANDED_KEY] = set()
        st.session_state[SELECTED_KEY] = None

    details = " · ".join(
        part for part in (cohort.course_type, cohort.start_date) if part
    )
    if details:
        st.caption(details)

    left, right = st.columns([1, 1.3], gap="large")
    with left, st.container(border=True):
        st.subheader("Curriculum Explorer")
        render_tree(service, TreeLoader(service), cohort)
    with right, st.container(border=True):
        render_generation_panel(
            service, provider, st.session_state.get(SELECTED_KEY)
        )
```

- [ ] **Step 4: Rewire `app.py`**

Remove `level_select`, `render_filters`, `render_journeys`, `render_generation_panel`, and `render_curriculum` from `app.py`. Remove the `streamlit.components.v1` and lesson-generator imports.

Keep `get_repository`, `get_provider`, the sidebar, title, counts captions, and navigation. Change the Curriculum branch to:

```python
if nav == "Curriculum":
    render_curriculum(service, get_provider())
```

`app.py` should now import `render_curriculum` from `dashboard.ui.curriculum` and contain no other page-rendering code.

- [ ] **Step 5: Tighten `list_tracks` to a required course**

Now that the old cascade is gone, change `list_tracks(course_id: int | None = None)` to `list_tracks(course_id: int)` in:

- `src/dashboard/repositories/base.py`
- `src/dashboard/repositories/sample.py`
- `src/dashboard/services/explorer.py`

Remove the `if course_id is None: return sorted(...)` branch from the sample repository. Update any test that calls `list_tracks()` without an argument; all remaining calls must pass a course id.

- [ ] **Step 6: Run the AppTest and service tests**

Run: `.venv/Scripts/python.exe -m pytest tests/test_explorer.py -q`

Expected: PASS.

- [ ] **Step 7: Run the full suite**

Run: `.venv/Scripts/python.exe -m pytest -q`

Expected: PASS.

- [ ] **Step 8: Commit**

```bash
git add src/dashboard/ui src/dashboard/repositories/base.py \
  src/dashboard/repositories/sample.py src/dashboard/services/explorer.py \
  app.py tests/test_explorer.py
git commit -m "Replace the track cascade with a cohort-first tree"
```

---

### Task 5: Empty states, documentation, and final verification

**Files:**
- Modify: `tests/test_explorer.py`
- Modify: `notes.md`

**Interfaces:**
- Consumes: the UI from Task 4 and the fixture from Task 1.
- Produces: tests that pin the empty states, and a durable record of the verified behavior.

- [ ] **Step 1: Write the failing empty-state tests**

Append to `tests/test_explorer.py`:

```python
def test_cohort_without_a_course_shows_info():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    app.selectbox(key="filter_cohort").select_index(3).run()

    assert any("This cohort has no course." in item.value for item in app.info)


def test_course_without_tracks_shows_caption():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    app.selectbox(key="filter_cohort").select_index(4).run()

    assert any("No tracks in this course." in item.value for item in app.caption)


def test_track_without_modules_shows_caption():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    app.button(key="tree_track_4").click().run()

    assert any("No modules in this track." in item.value for item in app.caption)


def test_module_without_chapters_shows_caption():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    app.selectbox(key="filter_cohort").select_index(2).run()
    app.button(key="tree_track_2").click().run()
    app.button(key="tree_module_21").click().run()

    assert any("No chapters in this module." in item.value for item in app.caption)


def test_chapter_without_lessons_shows_caption():
    app = AppTest.from_file(str(APP), default_timeout=15).run()

    app.selectbox(key="filter_cohort").select_index(2).run()
    app.button(key="tree_track_2").click().run()
    app.button(key="tree_module_20").click().run()
    app.button(key="tree_chapter_201").click().run()

    assert any("No lessons in this chapter." in item.value for item in app.caption)
```

- [ ] **Step 2: Run the empty-state tests and confirm they fail**

Run: `.venv/Scripts/python.exe -m pytest tests/test_explorer.py -q`

Expected: FAIL. The tree currently returns silently for a null course and renders empty branches with no message.

- [ ] **Step 3: Add the empty-state messages**

In `src/dashboard/ui/curriculum.py` change `render_tree`:

```python
if cohort.course_id is None:
    st.info("This cohort has no course.")
    return
```

After `tracks = loader.tracks(course.id)`:

```python
if not tracks:
    st.caption("No tracks in this course.")
    return
```

Inside the track loop, after `modules = loader.modules(track.id, expanded)`:

```python
if not modules:
    st.caption("No modules in this track.")
```

Inside the module loop, after `chapters = loader.chapters(module.id, expanded)`:

```python
if not chapters:
    st.caption("No chapters in this module.")
```

Inside the chapter loop, after `lessons = loader.lessons(chapter.id, expanded)`:

```python
if not lessons:
    st.caption("No lessons in this chapter.")
```

- [ ] **Step 4: Run the empty-state tests**

Run: `.venv/Scripts/python.exe -m pytest tests/test_explorer.py -q`

Expected: PASS.

- [ ] **Step 5: Update `notes.md`**

In section 9, mark the new phase done:

```markdown
- [x] P3b Cohort-first lazy tree (cohort -> course -> tracks -> modules ->
      chapters -> lessons; pure Streamlit tree)
```

Add to section 8 (Learning log):

```markdown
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
```

Leave the open question about verifying `course -> tracks` against live rows.

- [ ] **Step 6: Run the full suite**

Run: `.venv/Scripts/python.exe -m pytest -q`

Expected: PASS, with the count of tests shown in the output.

- [ ] **Step 7: Manual check**

Start the app:

```bash
.venv/Scripts/python.exe -m streamlit run app.py
```

Confirm, in the Curriculum page:

- The cohort selector defaults to "MS-CS Feb 2025".
- The course row reads "MS in Computer Science".
- Expanding Data Science shows Python Foundations and Statistics.
- Expanding Python Foundations shows Python Basics and Advanced Python.
- Expanding Python Basics shows the lessons.
- Selecting "Python Basics Review" fills the generation panel and shows the
  full cohort/course/track/module/chapter breadcrumb.
- Switching to "Web Dev Jan 2025" clears the open branch and the selection.

Streamlit does not hot-reload imported modules. Restart the server after edits
under `src/`. If you cannot view a browser, say so plainly instead of claiming
the manual check passed.

- [ ] **Step 8: Commit**

```bash
git add src/dashboard/ui/curriculum.py tests/test_explorer.py notes.md
git commit -m "Cover empty tree states and record the tree lessons"
```

---

## Definition of done

1. Every task's tests pass, and the full suite passes after Task 4 and Task 5.
2. The tree is lazy: blocked branches make no repository calls.
3. A cohort with no course and every empty branch shows an explicit message.
4. Switching cohorts clears expansion and selection.
5. No prompt, model, dependency, or source-database change.
6. `notes.md` records P3b and the Streamlit tree lessons.
7. Each task has one small commit with a clear message.
