"""Request and response models for the API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class SessionConfigOut(BaseModel):
    configured: bool
    model: str
    base_url: str


class SessionConfigIn(BaseModel):
    model: str
    api_key: str = ""
    clear_key: bool = False


class QuizExportIn(BaseModel):
    accepted_indices: list[int] = Field(default_factory=list)


class GenerationIn(BaseModel):
    lesson_id: int
    track_name: str = Field(min_length=1, max_length=300)
    module_name: str = Field(min_length=1, max_length=300)
    chapter_name: str = Field(min_length=1, max_length=300)
    generate_html: bool = True
    generate_quiz: bool = True
    question_count: int = Field(default=8, ge=1, le=20)
    difficulty: Literal["beginner", "intermediate", "advanced", "mixed"] = (
        "mixed"
    )


class KindStateOut(BaseModel):
    requested: bool
    status: str
    error: str
    model: str
    prompt_version: str
    tokens_in: int | None
    tokens_out: int | None
    full_html: str
    quiz_doc: dict | None
    source_kind: str
    history_warning: str


class JobOut(BaseModel):
    id: str
    stage: str
    lesson_id: int
    lesson_name: str
    lesson: KindStateOut
    quiz: KindStateOut
    error: str


class CountsOut(BaseModel):
    cohorts: int
    courses: int
    tracks: int
    modules: int
    chapters: int
    lessons: int


class CatalogCourse(BaseModel):
    id: int
    name: str
    label: str


class CatalogCohort(BaseModel):
    id: str
    name: str
    course_id: int
    label: str
    course_type: str = ""
    start_date: str = ""


class TrackOut(BaseModel):
    id: int
    name: str
    track_type: str = ""
    label: str


class ModuleOut(BaseModel):
    id: int
    name: str


class ChapterOut(BaseModel):
    id: int
    name: str


class LessonSummaryOut(BaseModel):
    id: int
    name: str
    label: str


class JourneyOut(BaseModel):
    id: int
    name: str


class ActivityOut(BaseModel):
    title: str
    kind: str
    url: str


class TracksResponse(BaseModel):
    tracks: list[TrackOut]


class ModulesResponse(BaseModel):
    modules: list[ModuleOut]


class ChaptersResponse(BaseModel):
    chapters: list[ChapterOut]


class LessonsResponse(BaseModel):
    lessons: list[LessonSummaryOut]


class JourneysResponse(BaseModel):
    journeys: list[JourneyOut]


class LessonDetailOut(BaseModel):
    id: int
    name: str
    activities: list[ActivityOut]
    activity_error: str = ""


class HistoryRowOut(BaseModel):
    lesson_name: str
    kind: str
    prompt_version: str
    model: str
    tokens_in: int | None
    tokens_out: int | None
    created_at: str


class HistoryResponse(BaseModel):
    rows: list[HistoryRowOut]


class CatalogResponse(BaseModel):
    source: Literal["live", "sample"]
    error: str
    counts: CountsOut
    courses: list[CatalogCourse]
    unassigned_course: CatalogCourse | None
    cohorts: list[CatalogCohort]
    data_source_label: str
