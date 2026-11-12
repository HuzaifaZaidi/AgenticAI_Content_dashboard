"""Request and response models for the API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class SessionConfigOut(BaseModel):
    configured: bool
    model: str
    base_url: str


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


class CatalogResponse(BaseModel):
    source: Literal["live", "sample"]
    error: str
    counts: CountsOut
    courses: list[CatalogCourse]
    unassigned_course: CatalogCourse | None
    cohorts: list[CatalogCohort]
    data_source_label: str
