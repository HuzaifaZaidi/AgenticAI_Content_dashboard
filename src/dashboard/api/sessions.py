"""Tab-scoped, in-memory sessions.

The browser holds the token only in a JavaScript variable, so a refresh
starts a new session and a second tab is independent — the same behaviour
as Streamlit session state. Keys are never persisted.
"""

from __future__ import annotations

import secrets
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from fastapi import Request

from dashboard.api.errors import AppError

if TYPE_CHECKING:
    from dashboard.api.jobs import Job
    from dashboard.models import Lesson, LessonActivity
    from dashboard.services.sources import ResolvedSource

IDLE_SECONDS = 2 * 60 * 60


@dataclass
class SessionState:
    token: str
    api_key: str | None = None
    model: str | None = None
    resolved_sources: dict[int, tuple["Lesson", "ResolvedSource"]] = field(
        default_factory=dict
    )
    activities: dict[int, list["LessonActivity"]] = field(
        default_factory=dict
    )
    jobs: dict[str, "Job"] = field(default_factory=dict)
    active_job_id: str | None = None
    recent_generations: deque[float] = field(default_factory=deque)
    lock: threading.RLock = field(default_factory=threading.RLock)
    last_seen: float = field(default_factory=time.monotonic)


class SessionStore:
    def __init__(self, idle_seconds: float = IDLE_SECONDS) -> None:
        self._idle_seconds = idle_seconds
        self._sessions: dict[str, SessionState] = {}
        self._lock = threading.RLock()

    def create(self) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._sessions[token] = SessionState(token=token)
        return token

    def get(self, token: str) -> SessionState | None:
        if not token:
            return None
        now = time.monotonic()
        with self._lock:
            session = self._sessions.get(token)
            if session is None:
                return None
            if now - session.last_seen > self._idle_seconds:
                self._sessions.pop(token, None)
                return None
            session.last_seen = now
            return session

    def evict_idle(self, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        with self._lock:
            stale = [
                token
                for token, session in self._sessions.items()
                if now - session.last_seen > self._idle_seconds
            ]
            for token in stale:
                self._sessions.pop(token, None)


class RateLimiter:
    """Per-key sliding window. Small, in-memory, and intentionally simple."""

    def __init__(self, limit: int = 240, window_seconds: float = 60.0) -> None:
        self._limit = limit
        self._window = window_seconds
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.RLock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and now - hits[0] > self._window:
                hits.popleft()
            if len(hits) >= self._limit:
                return False
            hits.append(now)
            return True


def require_session(request: Request) -> SessionState:
    token = request.headers.get("X-Session-Token", "").strip()
    store: SessionStore = request.app.state.sessions
    session = store.get(token)
    if session is None:
        raise AppError(
            401,
            "no_session",
            "Your session has expired. Reload the page.",
        )
    return session
