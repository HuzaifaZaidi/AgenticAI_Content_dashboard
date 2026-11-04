"""Provider contract and shared result types.

Services depend on this Protocol. Tests use a fake implementation; the app
uses DeepSeek. No prompt or schema logic lives here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class AIProviderError(Exception):
    """Base class for provider failures."""


class AITimeoutError(AIProviderError):
    """The provider did not answer within the configured timeout."""


class AIResponseError(AIProviderError):
    """The provider answered, but the payload was not a JSON object."""


@dataclass(frozen=True)
class AIResult:
    data: dict
    model: str
    tokens_in: int | None = None
    tokens_out: int | None = None


class AIProvider(Protocol):
    def complete_json(self, *, system: str, user: str) -> AIResult:
        """Return a parsed JSON object. Raise AIProviderError on failure."""
        ...
