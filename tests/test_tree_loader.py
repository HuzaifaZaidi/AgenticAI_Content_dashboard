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
