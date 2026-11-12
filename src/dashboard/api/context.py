"""Shared application state: repository, store, sessions, factories.

The repository is built lazily on first use, so importing the app never
contacts Metabase. A reload replaces it under a lock.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from dashboard.ai.deepseek import DeepSeekProvider
from dashboard.ai.provider import AIProvider
from dashboard.api.generation import run_generation
from dashboard.api.jobs import JobRunner
from dashboard.config import Settings
from dashboard.repositories.factory import RepositoryChoice, build_repository
from dashboard.services.explorer import ExplorerService
from dashboard.services.sources import SourceResolver
from dashboard.storage.db import GenerationStore

ROOT = Path(__file__).resolve().parents[3]
SAMPLE_PATH = ROOT / "data" / "sample_curriculum.json"

RepositoryFactory = Callable[[], RepositoryChoice]
ProviderFactory = Callable[[str, str], AIProvider]
ResolverFactory = Callable[[], SourceResolver]


def build_provider(
    api_key: str, model: str, settings: Settings
) -> AIProvider:
    return DeepSeekProvider(
        api_key=api_key,
        base_url=settings.deepseek_base_url,
        model=model,
        timeout_seconds=settings.ai_timeout_seconds,
    )


def build_resolver(settings: Settings) -> SourceResolver:
    return SourceResolver(html_base=settings.html_cdn_base_url)


@dataclass
class AppContext:
    settings: Settings
    store: GenerationStore
    repository_factory: RepositoryFactory
    provider_factory: ProviderFactory
    resolver_factory: ResolverFactory
    jobs: JobRunner
    generation_work: Callable[..., None]
    _repository_choice: RepositoryChoice | None = None
    lock: threading.RLock = field(default_factory=threading.RLock)

    @classmethod
    def build(
        cls,
        settings: Settings,
        *,
        repository_factory: RepositoryFactory | None = None,
        store: GenerationStore | None = None,
        provider_factory: ProviderFactory | None = None,
        resolver_factory: ResolverFactory | None = None,
        jobs: JobRunner | None = None,
        generation_work: Callable[..., None] | None = None,
    ) -> "AppContext":
        return cls(
            settings=settings,
            store=store or GenerationStore(settings.sqlite_path),
            repository_factory=repository_factory
            or (lambda: build_repository(settings, SAMPLE_PATH)),
            provider_factory=provider_factory
            or (lambda key, model: build_provider(key, model, settings)),
            resolver_factory=resolver_factory
            or (lambda: build_resolver(settings)),
            jobs=jobs or JobRunner(),
            generation_work=generation_work or run_generation,
        )

    def choice(self) -> RepositoryChoice:
        with self.lock:
            if self._repository_choice is None:
                self._repository_choice = self.repository_factory()
            return self._repository_choice

    def service(self) -> ExplorerService:
        return ExplorerService(self.choice().repository)

    def reload(self) -> None:
        choice = self.repository_factory()
        with self.lock:
            self._repository_choice = choice
