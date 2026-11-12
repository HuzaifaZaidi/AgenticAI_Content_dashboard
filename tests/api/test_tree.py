from fastapi.testclient import TestClient

from dashboard.api.main import create_app
from dashboard.models import LessonActivity
from dashboard.repositories.factory import RepositoryChoice
from tests.api.fakes import FakeRepository, RepositoryFactory


def make_client(settings, repo=None):
    factory = RepositoryFactory(
        RepositoryChoice(repo or FakeRepository(), "sample")
    )
    client = TestClient(create_app(settings=settings, repository_factory=factory))
    token = client.post("/api/session").json()["token"]
    return client, {"X-Session-Token": token}


class ActivityRepository(FakeRepository):
    def list_lesson_activities(self, lesson_id):
        return [
            LessonActivity(
                kind="assignment",
                title="Do the exercise",
                url="https://example.test/exercise",
            )
        ]


class BrokenActivityRepository(FakeRepository):
    def list_lesson_activities(self, lesson_id):
        raise RuntimeError("activities unavailable")


def test_tracks_are_labelled(settings):
    client, headers = make_client(settings)

    body = client.get("/api/courses/1/tracks", headers=headers).json()

    assert body["tracks"][0]["label"] == "Track"


def test_lessons_are_labelled(settings):
    client, headers = make_client(settings)

    body = client.get("/api/chapters/1/lessons", headers=headers).json()

    assert body["lessons"][0]["label"] == "Lesson · #1"


def test_tree_levels_return_children(settings):
    client, headers = make_client(settings)

    modules = client.get("/api/tracks/1/modules", headers=headers).json()
    chapters = client.get("/api/modules/1/chapters", headers=headers).json()

    assert modules["modules"][0]["name"] == "Module"
    assert chapters["chapters"][0]["name"] == "Chapter"


def test_lesson_detail_never_returns_content(settings):
    client, headers = make_client(settings)

    body = client.get("/api/lessons/1", headers=headers).json()

    assert "content" not in body
    assert "secret source text" not in str(body)
    assert body["activities"] == []


def test_activities_are_mapped(settings):
    client, headers = make_client(settings, ActivityRepository())

    body = client.get("/api/lessons/1", headers=headers).json()

    assert body["activities"] == [
        {
            "title": "Do the exercise",
            "kind": "assignment",
            "url": "https://example.test/exercise",
        }
    ]


def test_activity_failure_is_reported_without_breaking_the_page(settings):
    client, headers = make_client(settings, BrokenActivityRepository())

    body = client.get("/api/lessons/1", headers=headers).json()

    assert body["activities"] == []
    assert body["activity_error"] == "Could not load activities: activities unavailable"


def test_unknown_course_and_lesson_are_404(settings):
    client, headers = make_client(settings)

    course = client.get("/api/courses/999/tracks", headers=headers)
    lesson = client.get("/api/lessons/999", headers=headers)

    assert course.status_code == 404
    assert lesson.status_code == 404
    assert course.json()["error"]["code"] == "not_found"
