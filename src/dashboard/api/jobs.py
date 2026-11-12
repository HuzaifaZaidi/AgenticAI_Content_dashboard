"""Generation jobs.

A job starts a thread, moves through the same stages the Streamlit spinners
show, and stores per-kind results. Jobs are in memory and session-scoped.
"""

from __future__ import annotations

import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    from dashboard.api.context import AppContext
    from dashboard.api.schemas import GenerationIn
    from dashboard.api.sessions import SessionState

JOB_TTL_SECONDS = 60 * 60
MAX_QUEUE = 10
MAX_WORKERS = 2


@dataclass
class KindState:
    requested: bool
    status: str = "pending"
    error: str = ""
    model: str = ""
    prompt_version: str = ""
    tokens_in: int | None = None
    tokens_out: int | None = None
    full_html: str = ""
    quiz_doc: dict | None = None
    source_kind: str = ""
    history_warning: str = ""


@dataclass
class Job:
    id: str
    lesson_id: int
    lesson_name: str
    stage: str = "loading_source"
    lesson: KindState = field(default_factory=lambda: KindState(False))
    quiz: KindState = field(default_factory=lambda: KindState(False))
    error: str = ""
    created: float = field(default_factory=time.monotonic)

    @property
    def done(self) -> bool:
        return self.stage == "done"


class JobRunner:
    def __init__(
        self, max_workers: int = MAX_WORKERS, max_queue: int = MAX_QUEUE
    ) -> None:
        self._executor = ThreadPoolExecutor(
            max_workers=max_workers, thread_name_prefix="generation"
        )
        self._max_queue = max_queue
        self._active = 0
        self._lock = threading.Lock()

    def submit(self, work: Callable[[], None]) -> bool:
        with self._lock:
            if self._active >= self._max_queue:
                return False
            self._active += 1

        def run() -> None:
            try:
                work()
            finally:
                with self._lock:
                    self._active -= 1

        self._executor.submit(run)
        return True

    @property
    def active_count(self) -> int:
        with self._lock:
            return self._active


def new_job(job_id: str, lesson_id: int, lesson_name: str) -> Job:
    return Job(id=job_id, lesson_id=lesson_id, lesson_name=lesson_name)


def create_job_id() -> str:
    return uuid.uuid4().hex


def prune_jobs(session: "SessionState", now: float | None = None) -> None:
    now = time.monotonic() if now is None else now
    with session.lock:
        expired = [
            job_id
            for job_id, job in session.jobs.items()
            if job.done and now - job.created > JOB_TTL_SECONDS
        ]
        for job_id in expired:
            session.jobs.pop(job_id, None)


def start_job(
    context: "AppContext",
    session: "SessionState",
    job: Job,
    payload: "GenerationIn",
    work: Callable[["AppContext", "SessionState", Job, "GenerationIn"], None],
) -> bool:
    """Run ``work`` and always end the job and release the session lock."""

    def run() -> None:
        try:
            work(context, session, job, payload)
        except Exception as exc:  # never leave a job running forever
            job.error = str(exc)
            job.stage = "done"
        finally:
            job.stage = "done"
            with session.lock:
                if session.active_job_id == job.id:
                    session.active_job_id = None

    accepted = context.jobs.submit(run)
    if not accepted:
        with session.lock:
            session.jobs.pop(job.id, None)
            if session.active_job_id == job.id:
                session.active_job_id = None
    return accepted


def default_generation_work(
    context: "AppContext",
    session: "SessionState",
    job: Job,
    payload: "GenerationIn",
) -> None:
    """Replaced by the real workflow in the next task; keeps jobs finite."""
    job.stage = "done"
