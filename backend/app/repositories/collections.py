"""Repositorio de colecciones de lugares guardados (RF-08)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from psycopg import errors

from app.core.errors import ConflictError
from app.db.pool import DbPool


@dataclass(frozen=True, slots=True)
class CollectionRow:
    id: UUID
    name: str
    created_at: datetime
    place_ids: list[UUID]


class CollectionsRepository:
    def __init__(self, pool: DbPool) -> None:
        self._pool = pool

    async def list(self, user_id: UUID) -> list[CollectionRow]:
        async with self._pool.connection() as conn:
            rows = await (
                await conn.execute(
                    """SELECT c.id, c.name, c.created_at,
                              COALESCE(array_agg(i.place_id ORDER BY i.added_at DESC)
                                       FILTER (WHERE i.place_id IS NOT NULL), '{}') AS place_ids
                       FROM collections c
                       LEFT JOIN collection_items i ON i.collection_id = c.id
                       WHERE c.user_id = %s
                       GROUP BY c.id ORDER BY c.created_at""",
                    (user_id,),
                )
            ).fetchall()
        return [CollectionRow(**r) for r in rows]

    async def get(self, user_id: UUID, collection_id: UUID) -> CollectionRow | None:
        return next((c for c in await self.list(user_id) if c.id == collection_id), None)

    async def create(self, user_id: UUID, name: str) -> CollectionRow:
        try:
            async with self._pool.connection() as conn:
                row = await (
                    await conn.execute(
                        """INSERT INTO collections (user_id, name) VALUES (%s, %s)
                           RETURNING id, name, created_at""",
                        (user_id, name),
                    )
                ).fetchone()
        except errors.UniqueViolation as exc:
            raise ConflictError(f"Ya tienes una colección llamada '{name}'") from exc
        assert row is not None
        return CollectionRow(**row, place_ids=[])

    async def delete(self, user_id: UUID, collection_id: UUID) -> bool:
        async with self._pool.connection() as conn:
            cur = await conn.execute(
                "DELETE FROM collections WHERE id = %s AND user_id = %s", (collection_id, user_id)
            )
        return cur.rowcount > 0

    async def add_item(self, collection_id: UUID, place_id: UUID) -> bool:
        """Devuelve ``True`` si el lugar se añadió (``False`` si ya estaba)."""
        async with self._pool.connection() as conn:
            cur = await conn.execute(
                """INSERT INTO collection_items (collection_id, place_id) VALUES (%s, %s)
                   ON CONFLICT DO NOTHING""",
                (collection_id, place_id),
            )
        return cur.rowcount > 0

    async def remove_item(self, collection_id: UUID, place_id: UUID) -> bool:
        async with self._pool.connection() as conn:
            cur = await conn.execute(
                "DELETE FROM collection_items WHERE collection_id = %s AND place_id = %s",
                (collection_id, place_id),
            )
        return cur.rowcount > 0
