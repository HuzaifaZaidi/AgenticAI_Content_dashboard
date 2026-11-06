"""Schemas for AI output. Validation happens before anything is stored."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class LessonSection(BaseModel):
    heading: str = Field(min_length=1)
    body_html: str = Field(min_length=1)


class LessonDoc(BaseModel):
    title: str = Field(min_length=1)
    objectives: list[str] = Field(min_length=1)
    sections: list[LessonSection] = Field(min_length=1)
    key_takeaways: list[str] = Field(min_length=1)
    full_html: str = Field(min_length=1)


class QuizQuestion(BaseModel):
    question: str = Field(min_length=1)
    options: list[str] = Field(min_length=4, max_length=4)
    correct_index: int = Field(ge=0, le=3)
    correct_explanation: str = Field(min_length=1)
    incorrect_explanation: str = Field(min_length=1)
    difficulty: Literal["easy", "medium", "hard"]

    @field_validator("options")
    @classmethod
    def options_must_be_distinct_and_non_empty(cls, options: list[str]) -> list[str]:
        cleaned = [option.strip() for option in options]
        if any(not option for option in cleaned):
            raise ValueError("options must not be empty")
        if len({option.lower() for option in cleaned}) != 4:
            raise ValueError("options must be distinct")
        return cleaned

    @field_validator("difficulty", mode="before")
    @classmethod
    def normalize_difficulty(cls, value):
        if not isinstance(value, str):
            return value
        lowered = value.strip().lower()
        return {"beginner": "easy", "intermediate": "medium", "advanced": "hard"}.get(
            lowered, lowered
        )


class QuizDoc(BaseModel):
    questions: list[QuizQuestion] = Field(min_length=1)
