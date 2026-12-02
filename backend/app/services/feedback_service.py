"""Caso de uso: feedback loop (RF-08) y aprendizaje implícito (RN-04)."""

from __future__ import annotations

from uuid import UUID

from app.core.config import Settings
from app.core.errors import NotFoundError
from app.core.sanitize import sanitize_user_text
from app.domain.learning import effective_profile, interaction_eta, update_implicit
from app.domain.vectors import Vector
from app.repositories.interactions import InteractionsRepository
from app.repositories.places import PlacesRepository
from app.repositories.profiles import ProfilesRepository
from app.schemas.profile import InteractionIn, InteractionOut


class FeedbackService:
    def __init__(
        self,
        interactions: InteractionsRepository,
        places: PlacesRepository,
        profiles: ProfilesRepository,
        settings: Settings,
    ) -> None:
        self._interactions = interactions
        self._places = places
        self._profiles = profiles
        self._settings = settings

    async def record(self, user_id: UUID, data: InteractionIn) -> InteractionOut:
        if not await self._places.exists(data.place_id):
            raise NotFoundError("El lugar no existe")
        await self._profiles.ensure(user_id)

        review = sanitize_user_text(data.review_text, 1000)
        row = await self._interactions.add(user_id, data.place_id, data.type, data.rating, review)
        if data.rating is not None:
            await self._places.refresh_rating(data.place_id)
        if review:
            await self._places.mark_reembed(data.place_id)  # las reseñas alimentan embeddings

        learned = await self._learn(user_id, data.place_id, data.type, data.rating)
        return InteractionOut(
            id=row.id,
            place_id=row.place_id,
            type=data.type,
            rating=row.rating,
            review_text=row.review_text,
            created_at=row.created_at,
            profile_updated=learned,
        )

    async def _learn(self, user_id: UUID, place_id: UUID, kind: str, rating: int | None) -> bool:
        eta = interaction_eta(kind, rating, self._settings.interaction_weights)
        if eta <= 0:
            return False
        place_vec = await self._places.embedding(place_id)
        if place_vec is None:
            return False
        base_weight = self._settings.base_profile_weight

        def update(
            base: Vector | None, implicit: Vector | None
        ) -> tuple[Vector | None, Vector | None]:
            new_implicit = update_implicit(implicit, base, place_vec, eta)
            return new_implicit, effective_profile(base, new_implicit, base_weight)

        await self._profiles.update_vectors(user_id, update)
        return True
