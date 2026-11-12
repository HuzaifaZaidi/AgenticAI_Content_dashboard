"""Request and response models for the API."""

from __future__ import annotations

from pydantic import BaseModel


class SessionConfigOut(BaseModel):
    configured: bool
    model: str
    base_url: str
