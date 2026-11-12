"""Request and response models for the API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class SessionConfigOut(BaseModel):
    configured: bool
    model: str
    base_url: str


class SessionConfigIn(BaseModel):
    model: str
    api_key: str = ""
    clear_key: bool = False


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


class CatalogResponse(BaseModel):
    source: Literal["live", "sample"]
    error: str
    counts: CountsOut
    courses: list[CatalogCourse]
    unassigned_course: CatalogCourse | None
    cohorts: list[CatalogCohort]
    data_source_label: str
