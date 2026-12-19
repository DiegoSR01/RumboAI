"""Caso de uso: perfilado del usuario (RF-02) y vector de preferencias efectivo (RN-04)."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from uuid import UUID

from app.core.config import Settings
from app.domain.learning import effective_profile
from app.domain.taxonomy import (
    AMBIENCE_LABELS_ES,
    BUDGET_LEVEL,
    CATEGORY_LABELS_ES,
    CUISINE_LABELS_ES,
    DIET_LABELS_ES,
    INTEREST_LABELS_ES,
    tag,
)
from app.domain.vectors import Vector
from app.repositories.profiles import ProfilesRepository
from app.schemas.profile import Preferences, ProfileOut
from app.services.embeddings import Embedder


@dataclass(frozen=True, slots=True)
class ProfileContext:
    """Lo que el motor de recomendación necesita saber de un usuario."""

    vector: Vector | None
    wanted_tags: frozenset[str]
    budget_level: int | None
    radius_m: int | None
    summary: str | None = None  # gustos en lenguaje natural (contexto del prompt RAG)


ANONYMOUS = ProfileContext(vector=None, wanted_tags=frozenset(), budget_level=None, radius_m=None)


def preference_tags(p: Preferences) -> frozenset[str]:
    """Etiquetas explícitas → S_afinidad (el ambiente es blando: sólo va al vector)."""
    return frozenset(
        [tag("category", c.value) for c in p.categories]
        + [tag("cuisine", c) for c in p.cuisines]
        + [tag("interest", i) for i in p.interests]
        + [tag("diet", d) for d in p.dietary]
        + [tag("amenity", a) for a in p.amenities]
    )


def preference_text(p: Preferences) -> str | None:
    """Descripción en lenguaje natural de los gustos, para el vector base."""
    parts: list[str] = []
    if p.categories:
        parts.append("Me gustan: " + ", ".join(CATEGORY_LABELS_ES[c] for c in p.categories))
    if p.cuisines:
        parts.append("comida " + ", ".join(CUISINE_LABELS_ES[c] for c in p.cuisines))
    if p.interests:
        parts.append("me interesa " + ", ".join(INTEREST_LABELS_ES[i] for i in p.interests))
    if p.dietary:
        parts.append("necesito " + ", ".join(DIET_LABELS_ES[d] for d in p.dietary))
    if p.ambience != "any":
        parts.append("prefiero " + AMBIENCE_LABELS_ES[p.ambience])
    if p.about:
        parts.append(p.about)
    return ". ".join(parts) or None


class ProfileService:
    def __init__(self, repo: ProfilesRepository, embedder: Embedder, settings: Settings) -> None:
        self._repo = repo
        self._embedder = embedder
        self._base_weight = settings.base_profile_weight

    async def get(self, user_id: UUID) -> ProfileOut:
        await self._repo.ensure(user_id)
        row = await self._repo.get(user_id)
        assert row is not None
        return ProfileOut(
            user_id=user_id,
            preferences=Preferences.model_validate(row.preferences),
            onboarded=row.has_base,
            learned_from_interactions=row.has_implicit,
        )

    async def update(self, user_id: UUID, prefs: Preferences) -> ProfileOut:
        text = preference_text(prefs)
        base = await asyncio.to_thread(self._embedder.embed_query, text) if text else None
        await self._repo.save_preferences(
            user_id, prefs.model_dump(mode="json"), base, self.recompute_only
        )
        return await self.get(user_id)

    async def context_from_preferences(self, prefs: Preferences) -> ProfileContext:
        """Contexto para un invitado cuyos gustos viven en su navegador (sin cuenta)."""
        text = preference_text(prefs)
        vector = await asyncio.to_thread(self._embedder.embed_query, text) if text else None
        return self._build_context(prefs, vector, explicit=True)

    def _build_context(
        self, prefs: Preferences, vector: Vector | None, *, explicit: bool
    ) -> ProfileContext:
        return ProfileContext(
            vector=vector,
            wanted_tags=preference_tags(prefs),
            budget_level=BUDGET_LEVEL[prefs.budget] if prefs.budget else None,
            radius_m=prefs.radius_m if explicit else None,
            summary=preference_text(prefs),
        )

    async def context(self, user_id: UUID | None) -> ProfileContext:
        if user_id is None:
            return ANONYMOUS
        row = await self._repo.get(user_id)
        if row is None:
            return ANONYMOUS
        prefs = Preferences.model_validate(row.preferences)
        return self._build_context(prefs, row.preference_embedding, explicit=bool(row.preferences))

    def recompute_only(
        self, base: Vector | None, implicit: Vector | None
    ) -> tuple[Vector | None, Vector | None]:
        """``VectorUpdate`` que sólo recalcula el vector efectivo."""
        return implicit, effective_profile(base, implicit, self._base_weight)
