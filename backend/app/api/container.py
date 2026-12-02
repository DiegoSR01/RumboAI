"""Composition root: construye y cablea todas las dependencias una sola vez.

Toda la inyección de dependencias del sistema vive aquí; ningún otro módulo instancia
repositorios ni servicios. Los tests pueden construir un ``Container`` con dobles.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.core.config import Settings
from app.core.rate_limit import SlidingWindowLimiter
from app.db.pool import DbPool
from app.llm.client import LLMClient
from app.observability.telemetry import LogTelemetry, Telemetry
from app.repositories.collections import CollectionsRepository
from app.repositories.explanations import ExplanationCacheRepository
from app.repositories.interactions import InteractionsRepository
from app.repositories.places import PlacesRepository
from app.repositories.profiles import ProfilesRepository
from app.services.collections_service import CollectionsService
from app.services.embeddings import Embedder
from app.services.explanations import ExplanationService
from app.services.feedback_service import FeedbackService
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


def build_container(
    settings: Settings,
    pool: DbPool,
    embedder: Embedder,
    llm: LLMClient | None = None,
    telemetry: Telemetry | None = None,
) -> Container:
    places = PlacesRepository(pool)
    interactions = InteractionsRepository(pool)
    profiles_repo = ProfilesRepository(pool)
    profiles = ProfileService(profiles_repo, embedder, settings)
    feedback = FeedbackService(interactions, places, profiles_repo, settings)
    telemetry = telemetry or LogTelemetry()
    explainer = ExplanationService(llm, ExplanationCacheRepository(pool), telemetry, settings)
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
    )
