"""API routes."""

from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Depends, Request

from dashboard.api.context import AppContext
from dashboard.api.labels import (
    UNASSIGNED_COURSE_ID,
    UNASSIGNED_COURSE_NAME,
    course_labels,
    find_labels,
)
from dashboard.api.schemas import (
    CatalogCohort,
    CatalogCourse,
    CatalogResponse,
    CountsOut,
    SessionConfigOut,
)
from dashboard.api.sessions import SessionState, require_session
from dashboard.models import Course

router = APIRouter(prefix="/api")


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
