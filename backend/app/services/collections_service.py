"""Caso de uso: colecciones de lugares guardados. Guardar cuenta como interacción ``save``."""

from __future__ import annotations

from uuid import UUID

from app.core.errors import NotFoundError
from app.repositories.collections import CollectionRow, CollectionsRepository
from app.repositories.places import PlacesRepository
from app.repositories.profiles import ProfilesRepository
from app.schemas.places import PlaceSummary
from app.schemas.profile import CollectionOut, InteractionIn
from app.services.feedback_service import FeedbackService


class CollectionsService:
    def __init__(
        self,
        collections: CollectionsRepository,
        places: PlacesRepository,
        profiles: ProfilesRepository,
        feedback: FeedbackService,
    ) -> None:
        self._collections = collections
        self._places = places
        self._profiles = profiles
        self._feedback = feedback

    async def list(self, user_id: UUID) -> list[CollectionOut]:
        rows = await self._collections.list(user_id)
        all_ids = list(dict.fromkeys(pid for r in rows for pid in r.place_ids))
        summaries = {
            p.id: PlaceSummary.from_candidate(p) for p in await self._places.get_many(all_ids)
        }
        return [self._out(r, summaries) for r in rows]

    async def create(self, user_id: UUID, name: str) -> CollectionOut:
        await self._profiles.ensure(user_id)
        return self._out(await self._collections.create(user_id, name), {})

    async def delete(self, user_id: UUID, collection_id: UUID) -> None:
        if not await self._collections.delete(user_id, collection_id):
            raise NotFoundError("Colección no encontrada")

    async def add_place(self, user_id: UUID, collection_id: UUID, place_id: UUID) -> None:
        await self._owned(user_id, collection_id)
        if not await self._places.exists(place_id):
            raise NotFoundError("El lugar no existe")
        if await self._collections.add_item(collection_id, place_id):
            await self._feedback.record(user_id, InteractionIn(place_id=place_id, type="save"))

    async def remove_place(self, user_id: UUID, collection_id: UUID, place_id: UUID) -> None:
        await self._owned(user_id, collection_id)
        if not await self._collections.remove_item(collection_id, place_id):
            raise NotFoundError("El lugar no está en la colección")

    async def _owned(self, user_id: UUID, collection_id: UUID) -> CollectionRow:
        row = await self._collections.get(user_id, collection_id)
        if row is None:
            raise NotFoundError("Colección no encontrada")
        return row

    @staticmethod
    def _out(row: CollectionRow, summaries: dict[UUID, PlaceSummary]) -> CollectionOut:
        return CollectionOut(
            id=row.id,
            name=row.name,
            created_at=row.created_at,
            places=[summaries[p] for p in row.place_ids if p in summaries],
        )
