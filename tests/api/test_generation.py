import time

from fastapi.testclient import TestClient

from dashboard.ai.provider import AIProviderError, AIResult
from dashboard.api.generation import run_generation
from dashboard.api.main import create_app
from dashboard.services.sources import ResolvedSource
from dashboard.storage.db import GenerationStore
from tests.api.fakes import RepositoryFactory

PAYLOAD = {
    "lesson_id": 1,
    "track_name": "Track",
    "module_name": "Module",
    "chapter_name": "Chapter",
    "generate_html": True,
    "generate_quiz": True,
    "question_count": 1,
    "difficulty": "mixed",
}

DATA = {
    "title": "Generated Lesson",
    "objectives": ["Explain the source"],
    "sections": [{"heading": "Body", "body_html": "<p>Content</p>"}],
    "key_takeaways": ["One idea"],
    "full_html": "<p>Content</p>",
    "questions": [
        {
            "question": "What is a KPI?",
            "options": ["A metric", "A file", "A team", "A tool"],
            "correct_index": 0,
            "correct_explanation": "A KPI measures progress.",
            "incorrect_explanation": "The others are not metrics.",
            "difficulty": "easy",
        }
    ],
}


class FakeProvider:
    def __init__(self):
        self.calls = 0

    def complete_json(self, *, system, user):
        self.calls += 1
        return AIResult(
            data=DATA,
            model="fake-model",
            tokens_in=10,
            tokens_out=20,
        )


class QuizFailProvider(FakeProvider):
    def complete_json(self, *, system, user):
        self.calls += 1
        if self.calls == 1:
            return AIResult(
                data=DATA, model="fake-model", tokens_in=10, tokens_out=20
            )
        raise AIProviderError("quiz exploded")


_DEFAULT_SOURCE = object()


class FakeResolver:
    def __init__(self, result=_DEFAULT_SOURCE, error=None):
        self.result = (
            ResolvedSource("reading", "Source text for generation.")
            if result is _DEFAULT_SOURCE
            else result
        )
        self.error = error
        self.calls = 0

    def resolve(self, lesson, activities):
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.result


class FailingStore:
    def save_generation(self, **kwargs):
        raise RuntimeError("disk full")


def make_client(settings, provider=None, resolver=None, store=None):
    resolver = resolver or FakeResolver()
    app = create_app(
        settings=settings,
        repository_factory=RepositoryFactory(),
        provider_factory=lambda key, model: provider or FakeProvider(),
        resolver_factory=lambda: resolver,
        store=store,
        generation_work=run_generation,
    )
    client = TestClient(app)
    token = client.post("/api/session").json()["token"]
    headers = {"X-Session-Token": token}
    saved = client.put(
        "/api/session/config",
        headers=headers,
        json={"model": "deepseek-flash", "api_key": "sk-test"},
    )
    assert saved.status_code == 200
    return client, headers


def wait_for_job(client, headers, job_id, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        body = client.get(f"/api/jobs/{job_id}", headers=headers).json()
        if body["stage"] == "done":
            return body
        time.sleep(0.01)
    raise AssertionError("job did not finish")


def start(client, headers, **overrides):
    response = client.post(
        "/api/session/generations",
        headers=headers,
        json={**PAYLOAD, **overrides},
    )
    assert response.status_code == 202, response.text
    return response.json()["job_id"]


def test_generates_lesson_and_quiz_and_saves_history(settings):
    client, headers = make_client(settings)

    job = wait_for_job(client, headers, start(client, headers))

    assert job["lesson"]["status"] == "succeeded"
    assert job["quiz"]["status"] == "succeeded"
    assert job["lesson"]["model"] == "fake-model"
    assert job["lesson"]["full_html"] == "<p>Content</p>"
    assert job["lesson"]["history_warning"] == ""
    assert job["quiz"]["quiz_doc"]["questions"][0]["question"] == "What is a KPI?"

    rows = GenerationStore(settings.sqlite_path).list_recent()
    assert [row["kind"] for row in rows] == ["quiz", "lesson"]
    assert rows[0]["tokens_in"] == 10


def test_one_kind_can_fail_while_the_other_succeeds(settings):
    client, headers = make_client(settings, provider=QuizFailProvider())

    job = wait_for_job(client, headers, start(client, headers))

    assert job["lesson"]["status"] == "succeeded"
    assert job["quiz"]["status"] == "failed"
    assert "Quiz generation failed after 2 attempts" in job["quiz"]["error"]
    assert len(GenerationStore(settings.sqlite_path).list_recent()) == 1


def test_unpublished_notion_is_reported_without_calling_the_model(settings):
    provider = FakeProvider()
    resolver = FakeResolver(
        result=ResolvedSource(
            "notion", "", "https://notion.test/page", published=False
        )
    )
    client, headers = make_client(
        settings, provider=provider, resolver=resolver
    )

    job = wait_for_job(client, headers, start(client, headers))

    assert job["error"] == (
        "This Notion page is not published; generation is unavailable."
    )
    assert job["lesson"]["status"] == "pending"
    assert provider.calls == 0
    assert GenerationStore(settings.sqlite_path).list_recent() == []


def test_no_usable_source_is_reported(settings):
    client, headers = make_client(
        settings, resolver=FakeResolver(result=None)
    )

    job = wait_for_job(client, headers, start(client, headers))

    assert job["error"] == "This lesson has no usable source."


def test_source_load_failure_is_reported(settings):
    client, headers = make_client(
        settings, resolver=FakeResolver(error=RuntimeError("boom"))
    )

    job = wait_for_job(client, headers, start(client, headers))

    assert job["error"] == "Could not load the lesson source: boom"


def test_history_failure_is_a_warning_not_a_failed_generation(settings):
    client, headers = make_client(settings, store=FailingStore())

    job = wait_for_job(
        client, headers, start(client, headers, generate_quiz=False)
    )

    assert job["lesson"]["status"] == "succeeded"
    assert job["lesson"]["history_warning"] == (
        "Generated, but could not save to history: disk full"
    )


def test_resolved_source_is_cached_for_the_session(settings):
    resolver = FakeResolver()
    client, headers = make_client(settings, resolver=resolver)

    first = wait_for_job(
        client, headers, start(client, headers, generate_quiz=False)
    )
    second = wait_for_job(
        client, headers, start(client, headers, generate_quiz=False)
    )

    assert first["lesson"]["status"] == "succeeded"
    assert second["lesson"]["status"] == "succeeded"
    assert resolver.calls == 1
