"""API routes."""

from __future__ import annotations

import re
import time
from collections import deque
from dataclasses import asdict

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response

from dashboard.api.context import AppContext
from dashboard.api.errors import AppError
from dashboard.api.labels import (
    UNASSIGNED_COURSE_ID,
    UNASSIGNED_COURSE_NAME,
    course_labels,
    find_labels,
    track_labels,
)
from dashboard.api.jobs import (
    KindState,
    create_job_id,
    new_job,
    prune_jobs,
    start_job,
)
from dashboard.api.schemas import (
    ActivityOut,
    CatalogCohort,
    CatalogCourse,
    CatalogResponse,
    ChaptersResponse,
    ChapterOut,
    CountsOut,
    GenerationIn,
    HistoryResponse,
    HistoryRowOut,
    JobOut,
    JourneysResponse,
    JourneyOut,
    KindStateOut,
    LessonDetailOut,
    LessonsResponse,
    LessonSummaryOut,
    ModulesResponse,
    ModuleOut,
    QuizExportIn,
    SessionConfigIn,
    SessionConfigOut,
    TracksResponse,
    TrackOut,
)
from dashboard.ai.schemas import QuizDoc
from dashboard.api.sessions import SessionState, require_session
from dashboard.models import Course
from dashboard.repositories.base import NotFoundError
from dashboard.services.export_service import (
    build_lesson_html,
    build_quiz_workbook,
    safe_filename,
)

router = APIRouter(prefix="/api")

_MODEL_PATTERN = re.compile(r"[A-Za-z0-9._:/@-]+")

GENERATION_LIMIT = 10
GENERATION_WINDOW_SECONDS = 60 * 60


def _context(request: Request) -> AppContext:
    return request.app.state.context


@router.post("/session")
def create_session(request: Request) -> dict[str, str]:
    return {"token": request.app.state.sessions.create()}


@router.get("/session/config", response_model=SessionConfigOut)
def get_session_config(
    request: Request,
    session: SessionState = Depends(require_session),
) -> SessionConfigOut:
    settings = request.app.state.settings
    return SessionConfigOut(
        configured=bool(session.api_key),
        model=session.model or settings.deepseek_model,
        base_url=settings.deepseek_base_url,
    )


@router.put("/session/config", response_model=SessionConfigOut)
def update_session_config(
    payload: SessionConfigIn,
    request: Request,
    session: SessionState = Depends(require_session),
) -> SessionConfigOut:
    settings = request.app.state.settings
    model_value = (payload.model or "").strip()
    key_value = (payload.api_key or "").strip()

    if not _MODEL_PATTERN.fullmatch(model_value):
        raise AppError(
            422,
            "invalid_settings",
            "Model must be a non-empty name without spaces or line breaks.",
        )
    if payload.clear_key and key_value:
        raise AppError(
            422,
            "invalid_settings",
            "Choose either a new key or removal, not both.",
        )
    if key_value and any(character.isspace() for character in key_value):
        raise AppError(
            422,
            "invalid_settings",
            "API key must not contain spaces or line breaks.",
        )

    with session.lock:
        session.model = model_value
        if payload.clear_key:
            session.api_key = None
        elif key_value:
            session.api_key = key_value

    return SessionConfigOut(
        configured=bool(session.api_key),
        model=session.model or settings.deepseek_model,
        base_url=settings.deepseek_base_url,
    )


@router.post("/session/generations", status_code=202)
def start_generation(
    payload: GenerationIn,
    request: Request,
    session: SessionState = Depends(require_session),
) -> dict[str, str]:
    if not payload.generate_html and not payload.generate_quiz:
        raise AppError(
            422, "nothing_selected", "Select HTML, quiz, or both."
        )
    if not session.api_key:
        raise AppError(
            409,
            "no_api_key",
            "Set your DeepSeek API key in Settings before generating. "
            "Your key is used only for your session.",
        )

    now = time.monotonic()
    with session.lock:
        session.recent_generations = deque(
            stamp
            for stamp in session.recent_generations
            if now - stamp <= GENERATION_WINDOW_SECONDS
        )
        if len(session.recent_generations) >= GENERATION_LIMIT:
            raise AppError(
                429,
                "rate_limited",
                "Generation limit reached. Try again later.",
            )
        if session.active_job_id:
            active = session.jobs.get(session.active_job_id)
            if active is not None and not active.done:
                raise AppError(
                    409,
                    "job_in_progress",
                    "A generation is already running for this session.",
                )
            session.active_job_id = None

    context = _context(request)
    try:
        lesson = context.service().get_lesson(payload.lesson_id)
    except NotFoundError as exc:
        raise _not_found(exc) from exc

    job = new_job(create_job_id(), lesson.id, lesson.name)
    job.lesson = KindState(requested=payload.generate_html)
    job.quiz = KindState(requested=payload.generate_quiz)
    with session.lock:
        session.jobs[job.id] = job
        session.active_job_id = job.id

    if not start_job(
        context, session, job, payload, context.generation_work
    ):
        raise AppError(
            429, "busy", "The service is busy. Try again shortly."
        )

    with session.lock:
        session.recent_generations.append(now)
    return {"job_id": job.id}


@router.get("/jobs/{job_id}", response_model=JobOut)
def get_job(
    job_id: str,
    session: SessionState = Depends(require_session),
) -> JobOut:
    prune_jobs(session)
    with session.lock:
        job = session.jobs.get(job_id)
    if job is None:
        raise AppError(404, "not_found", "Job not found.")

    return JobOut(
        id=job.id,
        stage=job.stage,
        lesson_id=job.lesson_id,
        lesson_name=job.lesson_name,
        lesson=KindStateOut(**asdict(job.lesson)),
        quiz=KindStateOut(**asdict(job.quiz)),
        error=job.error,
    )


def _session_job(session: SessionState, job_id: str):
    prune_jobs(session)
    with session.lock:
        job = session.jobs.get(job_id)
    if job is None:
        raise AppError(404, "not_found", "Job not found.")
    return job


@router.get("/jobs/{job_id}/download/html")
def download_lesson_html(
    job_id: str,
    session: SessionState = Depends(require_session),
) -> Response:
    job = _session_job(session, job_id)
    if job.lesson.status != "succeeded":
        raise AppError(409, "not_ready", "The lesson is not ready.")
    html = build_lesson_html(job.lesson_name, job.lesson.full_html)
    filename = safe_filename(job.lesson_name, ".html")
    return Response(
        content=html,
        media_type="text/html",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        },
    )


@router.get("/jobs/{job_id}/download/quiz")
def download_quiz(
    job_id: str,
    session: SessionState = Depends(require_session),
) -> Response:
    job = _session_job(session, job_id)
    if job.quiz.status != "succeeded" or job.quiz.quiz_doc is None:
        raise AppError(409, "not_ready", "The quiz is not ready.")
    workbook = build_quiz_workbook(
        job.lesson_name, QuizDoc.model_validate(job.quiz.quiz_doc)
    )
    filename = safe_filename(job.lesson_name, ".xlsx")
    return Response(
        content=workbook,
        media_type=(
            "application/vnd.openxmlformats-officedocument"
            ".spreadsheetml.sheet"
        ),
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        },
    )


def _curated_quiz(job, accepted_indices: list[int]):
    if job.quiz.status != "succeeded" or job.quiz.quiz_doc is None:
        raise AppError(409, "not_ready", "The quiz is not ready.")

    doc = QuizDoc.model_validate(job.quiz.quiz_doc)
    indices = sorted({int(index) for index in accepted_indices})
    if not indices:
        raise AppError(
            422, "no_questions", "Accept at least one question."
        )
    if any(index < 0 or index >= len(doc.questions) for index in indices):
        raise AppError(
            422,
            "invalid_selection",
            "The question selection is out of range.",
        )
    return QuizDoc(questions=[doc.questions[index] for index in indices])


@router.post("/jobs/{job_id}/quiz/export")
def export_curated_quiz(
    job_id: str,
    payload: QuizExportIn,
    session: SessionState = Depends(require_session),
) -> Response:
    job = _session_job(session, job_id)
    quiz = _curated_quiz(job, payload.accepted_indices)
    workbook = build_quiz_workbook(job.lesson_name, quiz)
    filename = safe_filename(job.lesson_name, ".xlsx")
    return Response(
        content=workbook,
        media_type=(
            "application/vnd.openxmlformats-officedocument"
            ".spreadsheetml.sheet"
        ),
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        },
    )


@router.post("/jobs/{job_id}/quiz/export/json")
def export_curated_quiz_json(
    job_id: str,
    payload: QuizExportIn,
    session: SessionState = Depends(require_session),
) -> Response:
    job = _session_job(session, job_id)
    quiz = _curated_quiz(job, payload.accepted_indices)
    filename = safe_filename(job.lesson_name, ".json")
    return Response(
        content=quiz.model_dump_json(indent=2),
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        },
    )


@router.get("/history", response_model=HistoryResponse)
def get_history(
    request: Request,
    _session: SessionState = Depends(require_session),
) -> HistoryResponse:
    rows = _context(request).store.list_recent()
    return HistoryResponse(
        rows=[
            HistoryRowOut(
                lesson_name=row["lesson_name"],
                kind=row["kind"],
                prompt_version=row["prompt_version"],
                model=row["model"],
                tokens_in=row["tokens_in"],
                tokens_out=row["tokens_out"],
                created_at=row["created_at"],
            )
            for row in rows
        ]
    )


@router.get("/catalog", response_model=CatalogResponse)
def get_catalog(
    request: Request,
    _session: SessionState = Depends(require_session),
) -> CatalogResponse:
    context = _context(request)
    choice = context.choice()
    service = context.service()
    counts = service.counts()
    courses = service.list_courses()
    unassigned = service.list_unassigned_cohorts()

    unassigned_course: Course | None = None
    course_options = list(courses)
    if unassigned:
        unassigned_course = Course(
            id=UNASSIGNED_COURSE_ID, name=UNASSIGNED_COURSE_NAME
        )
        course_options.append(unassigned_course)

    labels = course_labels(course_options)
    pairs = [
        (course, cohort)
        for course in courses
        for cohort in service.list_cohorts(course.id)
    ]
    if unassigned_course is not None:
        pairs.extend((unassigned_course, cohort) for cohort in unassigned)
    finder_labels = find_labels(pairs)

    return CatalogResponse(
        source=choice.source,  # type: ignore[arg-type]
        error=choice.error,
        counts=CountsOut(**asdict(counts)),
        courses=[
            CatalogCourse(id=course.id, name=course.name, label=labels[course.id])
            for course in course_options
        ],
        unassigned_course=(
            CatalogCourse(
                id=unassigned_course.id,
                name=unassigned_course.name,
                label=labels[unassigned_course.id],
            )
            if unassigned_course is not None
            else None
        ),
        cohorts=[
            CatalogCohort(
                id=cohort.id,
                name=cohort.name,
                course_id=course.id,
                label=finder_labels[(course.id, cohort.id)],
                course_type=cohort.course_type,
                start_date=cohort.start_date,
            )
            for course, cohort in pairs
        ],
        data_source_label=(
            "Live Metabase" if choice.source == "live" else "Synthetic sample"
        ),
    )


@router.post("/reload")
def reload_data(
    request: Request,
    _session: SessionState = Depends(require_session),
) -> dict[str, bool]:
    _context(request).reload()
    return {"ok": True}


def _not_found(exc: NotFoundError) -> AppError:
    return AppError(404, "not_found", str(exc) or "Not found.")


@router.get("/courses/{course_id}/tracks", response_model=TracksResponse)
def get_tracks(
    course_id: int,
    request: Request,
    _session: SessionState = Depends(require_session),
) -> TracksResponse:
    service = _context(request).service()
    try:
        service.get_course(course_id)
        tracks = service.list_tracks(course_id)
    except NotFoundError as exc:
        raise _not_found(exc) from exc
    labels = track_labels(tracks)
    return TracksResponse(
        tracks=[
            TrackOut(
                id=track.id,
                name=track.name,
                track_type=track.track_type,
                label=labels[track.id],
            )
            for track in tracks
        ]
    )


@router.get("/tracks/{track_id}/modules", response_model=ModulesResponse)
def get_modules(
    track_id: int,
    request: Request,
    _session: SessionState = Depends(require_session),
) -> ModulesResponse:
    try:
        modules = _context(request).service().list_modules(track_id)
    except NotFoundError as exc:
        raise _not_found(exc) from exc
    return ModulesResponse(
        modules=[ModuleOut(id=module.id, name=module.name) for module in modules]
    )


@router.get("/modules/{module_id}/chapters", response_model=ChaptersResponse)
def get_chapters(
    module_id: int,
    request: Request,
    _session: SessionState = Depends(require_session),
) -> ChaptersResponse:
    try:
        chapters = _context(request).service().list_chapters(module_id)
    except NotFoundError as exc:
        raise _not_found(exc) from exc
    return ChaptersResponse(
        chapters=[
            ChapterOut(id=chapter.id, name=chapter.name)
            for chapter in chapters
        ]
    )


@router.get("/chapters/{chapter_id}/lessons", response_model=LessonsResponse)
def get_lessons(
    chapter_id: int,
    request: Request,
    _session: SessionState = Depends(require_session),
) -> LessonsResponse:
    try:
        lessons = _context(request).service().list_lessons(chapter_id)
    except NotFoundError as exc:
        raise _not_found(exc) from exc
    return LessonsResponse(
        lessons=[
            LessonSummaryOut(
                id=lesson.id,
                name=lesson.name,
                label=f"{lesson.name} · #{lesson.id}",
            )
            for lesson in lessons
        ]
    )


@router.get("/tracks/{track_id}/journeys", response_model=JourneysResponse)
def get_journeys(
    track_id: int,
    request: Request,
    _session: SessionState = Depends(require_session),
) -> JourneysResponse:
    try:
        journeys = _context(request).service().journeys_for_track(track_id)
    except NotFoundError as exc:
        raise _not_found(exc) from exc
    return JourneysResponse(
        journeys=[
            JourneyOut(id=journey.id, name=journey.name)
            for journey in journeys
        ]
    )


@router.get("/lessons/{lesson_id}", response_model=LessonDetailOut)
def get_lesson(
    lesson_id: int,
    request: Request,
    _session: SessionState = Depends(require_session),
) -> LessonDetailOut:
    service = _context(request).service()
    try:
        lesson = service.get_lesson(lesson_id)
    except NotFoundError as exc:
        raise _not_found(exc) from exc

    activities = []
    activity_error = ""
    try:
        activities = service.list_lesson_activities(lesson_id)
    except Exception as exc:  # the UI shows this and keeps the page usable
        activity_error = f"Could not load activities: {exc}"

    return LessonDetailOut(
        id=lesson.id,
        name=lesson.name,
        activities=[
            ActivityOut(
                title=activity.title or activity.kind,
                kind=activity.kind,
                url=activity.url or "",
            )
            for activity in activities
        ],
        activity_error=activity_error,
    )
