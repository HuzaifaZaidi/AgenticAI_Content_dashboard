"""Schemas for AI output. Validation happens before anything is stored."""

from __future__ import annotations

from pydantic import BaseModel, Field


class LessonSection(BaseModel):
    heading: str = Field(min_length=1)
    body_html: str = Field(min_length=1)


class LessonDoc(BaseModel):
    title: str = Field(min_length=1)
    objectives: list[str] = Field(min_length=1)
    sections: list[LessonSection] = Field(min_length=1)
    key_takeaways: list[str] = Field(min_length=1)
    full_html: str = Field(min_length=1)
