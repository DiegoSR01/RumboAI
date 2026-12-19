"""Composition root: construye y cablea todas las dependencias una sola vez.

Toda la inyección de dependencias del sistema vive aquí; ningún otro módulo instancia
repositorios ni servicios. Los tests pueden construir un ``Container`` con dobles.
"""

from __future__ import annotations

from dataclasses import dataclass

import httpx

from app.core.config import Settings
from app.core.rate_limit import SlidingWindowLimiter
from app.db.pool import DbPool
from app.etl.sources.http import make_client
from app.llm.client import LLMClient
from app.observability.telemetry import LogTelemetry, Telemetry
from app.repositories.collections import CollectionsRepository
from app.repositories.coverage import CoverageRepository
from app.repositories.explanations import ExplanationCacheRepository
from app.repositories.interactions import InteractionsRepository
from app.repositories.places import PlacesRepository
from app.repositories.profiles import ProfilesRepository
from app.services.collections_service import CollectionsService
from app.services.coverage import CoverageService
from app.services.embeddings import Embedder
from app.services.explanations import ExplanationService
from app.services.feedback_service import FeedbackService
from app.services.geocoding import GeocodingService
from app.services.profile_service import ProfileService
from app.services.recommender import RecommenderService


@dataclass
class Container:
    settings: Settings
    pool: DbPool
    embedder: Embedder
    places: PlacesRepository
    interactions: InteractionsRepository
    profiles: ProfileService
    feedback: FeedbackService
    collections: CollectionsService
    recommender: RecommenderService
    ai_limiter: SlidingWindowLimiter
    explainer: ExplanationService
    llm: LLMClient | None
    http: httpx.AsyncClient
    geocoding: GeocodingService
    coverage: CoverageService
    geo_limiter: SlidingWindowLimiter
    explore_limiter: SlidingWindowLimiter

    async def aclose(self) -> None:
        await self.geocoding.aclose()
        await self.http.aclose()
        if self.llm is not None and hasattr(self.llm, "aclose"):
            await self.llm.aclose()


def build_container(
    settings: Settings,
    pool: DbPool,
    embedder: Embedder,
    llm: LLMClient | None = None,
    telemetry: Telemetry | None = None,
    http: httpx.AsyncClient | None = None,
    geocoding: GeocodingService | None = None,
) -> Container:
    places = PlacesRepository(pool)
    interactions = InteractionsRepository(pool)
    profiles_repo = ProfilesRepository(pool)
    profiles = ProfileService(profiles_repo, embedder, settings)
    feedback = FeedbackService(interactions, places, profiles_repo, settings)
    telemetry = telemetry or LogTelemetry()
    explainer = ExplanationService(llm, ExplanationCacheRepository(pool), telemetry, settings)
    http = http or make_client()
    return Container(
        settings=settings,
        pool=pool,
        embedder=embedder,
        places=places,
        interactions=interactions,
        profiles=profiles,
        feedback=feedback,
        collections=CollectionsService(
            CollectionsRepository(pool), places, profiles_repo, feedback
        ),
        recommender=RecommenderService(
            places, interactions, profiles, embedder, settings, explainer, telemetry
        ),
        ai_limiter=SlidingWindowLimiter(settings.ai_rate_limit_per_minute),
        explainer=explainer,
        llm=llm,
        http=http,
        geocoding=geocoding or GeocodingService(),
        coverage=CoverageService(CoverageRepository(pool), places, embedder, http, settings),
        geo_limiter=SlidingWindowLimiter(settings.geo_rate_limit_per_minute),
        explore_limiter=SlidingWindowLimiter(settings.explore_rate_limit_per_minute),
    )
