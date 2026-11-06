"""Choose the curriculum repository at startup.

Live Metabase when credentials exist; synthetic samples otherwise. A live
failure never hides itself: the caller receives the error and must show it.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from dashboard.config import Settings
from dashboard.repositories.base import CurriculumRepository
from dashboard.repositories.metabase import MetabaseCurriculumRepository
from dashboard.repositories.metabase_client import MetabaseClient
from dashboard.repositories.sample import SampleCurriculumRepository

METABASE_TIMEOUT_SECONDS = 60.0


@dataclass(frozen=True)
class RepositoryChoice:
    repository: CurriculumRepository
    source: str  # "live" or "sample"
    error: str = ""


def build_repository(
    settings: Settings,
    sample_path: str | Path,
    *,
    live_factory: Callable = MetabaseCurriculumRepository,
) -> RepositoryChoice:
    if not settings.has_metabase:
        return RepositoryChoice(
            SampleCurriculumRepository.from_file(sample_path), "sample"
        )

    try:
        client = MetabaseClient(
            settings.metabase_url,
            settings.metabase_api_key,
            timeout=METABASE_TIMEOUT_SECONDS,
        )
        repository = live_factory(client)
    except Exception as exc:  # startup must not crash the whole app
        message = f"{type(exc).__name__}: {exc}"[:300]
        return RepositoryChoice(
            SampleCurriculumRepository.from_file(sample_path), "sample", message
        )

    return RepositoryChoice(repository, "live")
