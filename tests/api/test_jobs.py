import threading
import time

from fastapi.testclient import TestClient

from dashboard.api.jobs import JobRunner
from dashboard.api.main import create_app
from tests.api.fakes import RepositoryFactory

VALID = {
    "lesson_id": 1,
    "track_name": "Track",
    "module_name": "Module",
    "chapter_name": "Chapter",
    "generate_html": True,
    "generate_quiz": True,
    "question_count": 8,
    "difficulty": "mixed",
}


class BlockingWork:
    def __init__(self) -> None:
        self.started = threading.Event()
        self.release = threading.Event()

    def __call__(self, context, session, job, payload) -> None:
        self.started.set()
        self.release.wait(2)
        job.stage = "done"


def finish_work(context, session, job, payload) -> None:
    job.stage = "done"


def make_client(settings, work=finish_work):
    app = create_app(
        settings=settings,
        repository_factory=RepositoryFactory(),
        generation_work=work,
    )
    client = TestClient(app)
    token = client.post("/api/session").json()["token"]
    return client, {"X-Session-Token": token}


def configure(client, headers) -> None:
    response = client.put(
        "/api/session/config",
        headers=headers,
        json={"model": "deepseek-flash", "api_key": "sk-test"},
    )
    assert response.status_code == 200


def wait_for_job(client, headers, job_id, timeout=2.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        body = client.get(f"/api/jobs/{job_id}", headers=headers).json()
        if body["stage"] == "done":
            return body
        time.sleep(0.01)
    raise AssertionError("job did not finish")


def test_generation_requires_a_key(settings):
    client, headers = make_client(settings)

    response = client.post(
        "/api/session/generations", headers=headers, json=VALID
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "no_api_key"


def test_at_least_one_kind_is_required(settings):
    client, headers = make_client(settings)
    configure(client, headers)

    response = client.post(
        "/api/session/generations",
        headers=headers,
        json={**VALID, "generate_html": False, "generate_quiz": False},
    )

    assert response.status_code == 422
    assert response.json()["error"]["message"] == "Select HTML, quiz, or both."


def test_unknown_lesson_is_404(settings):
    client, headers = make_client(settings)
    configure(client, headers)

    response = client.post(
        "/api/session/generations",
        headers=headers,
        json={**VALID, "lesson_id": 999},
    )

    assert response.status_code == 404


def test_job_completes_and_reports_requested_kinds(settings):
    client, headers = make_client(settings)
    configure(client, headers)

    started = client.post(
        "/api/session/generations", headers=headers, json=VALID
    )

    assert started.status_code == 202
    body = wait_for_job(client, headers, started.json()["job_id"])
    assert body["lesson"]["requested"] is True
    assert body["quiz"]["requested"] is True
    assert body["lesson_name"] == "Lesson"


def test_job_is_scoped_to_one_session(settings):
    work = BlockingWork()
    client, headers = make_client(settings, work)
    configure(client, headers)

    job_id = client.post(
        "/api/session/generations", headers=headers, json=VALID
    ).json()["job_id"]
    assert work.started.wait(2)

    other = client.post("/api/session").json()["token"]
    other_headers = {"X-Session-Token": other}

    response = client.get(f"/api/jobs/{job_id}", headers=other_headers)

    assert response.status_code == 404
    work.release.set()
    wait_for_job(client, headers, job_id)


def test_second_active_job_is_rejected(settings):
    work = BlockingWork()
    client, headers = make_client(settings, work)
    configure(client, headers)

    first = client.post(
        "/api/session/generations", headers=headers, json=VALID
    )
    assert first.status_code == 202
    assert work.started.wait(2)

    second = client.post(
        "/api/session/generations", headers=headers, json=VALID
    )

    assert second.status_code == 409
    assert second.json()["error"]["code"] == "job_in_progress"
    work.release.set()
    wait_for_job(client, headers, first.json()["job_id"])


def test_generation_rate_limit(settings):
    client, headers = make_client(settings)
    configure(client, headers)
    session = client.app.state.sessions.get(headers["X-Session-Token"])
    session.recent_generations.extend([time.monotonic()] * 10)

    response = client.post(
        "/api/session/generations", headers=headers, json=VALID
    )

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "rate_limited"


def test_job_runner_queue_is_bounded():
    release = threading.Event()

    def block():
        release.wait(2)

    runner = JobRunner(max_workers=1, max_queue=1)

    assert runner.submit(block) is True
    assert runner.submit(block) is False
    release.set()
