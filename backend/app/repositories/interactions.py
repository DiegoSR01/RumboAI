"""Repositorio de interacciones (feedback loop RF-08)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.db.pool import DbPool


@dataclass(frozen=True, slots=True)
class InteractionRow:
    id: UUID
    place_id: UUID
    interaction_type: str
    rating: int | None
    review_text: str | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class ReviewRow:
    rating: int | None
    review_text: str
    created_at: datetime


class InteractionsRepository:
    def __init__(self, pool: DbPool) -> None:
        self._pool = pool

    async def add(
        self,
        user_id: UUID,
        place_id: UUID,
        interaction_type: str,
        rating: int | None = None,
        review_text: str | None = None,
    ) -> InteractionRow:
        async with self._pool.connection() as conn:
            row = await (
                await conn.execute(
                    """INSERT INTO user_interactions
                           (user_id, place_id, interaction_type, rating, review_text)
                       VALUES (%s, %s, %s, %s, %s)
                       RETURNING id, place_id, interaction_type, rating, review_text, created_at""",
                    (user_id, place_id, interaction_type, rating, review_text),
                )
            ).fetchone()
        assert row is not None
        return InteractionRow(**row)

    async def list_for_user(self, user_id: UUID, limit: int = 50) -> list[InteractionRow]:
        async with self._pool.connection() as conn:
            rows = await (
                await conn.execute(
                    """SELECT id, place_id, interaction_type, rating, review_text, created_at
                       FROM user_interactions WHERE user_id = %s
                       ORDER BY created_at DESC LIMIT %s""",
                    (user_id, limit),
                )
            ).fetchall()
        return [InteractionRow(**r) for r in rows]

    async def dismissed_place_ids(self, user_id: UUID, ttl_days: int) -> frozenset[UUID]:
        """Lugares marcados "No me interesa" dentro de la ventana de penalización temporal."""
        async with self._pool.connection() as conn:
            rows = await (
                await conn.execute(
                    """SELECT DISTINCT place_id FROM user_interactions
                       WHERE user_id = %s AND interaction_type = 'dismiss'
                         AND created_at > NOW() - make_interval(days => %s)""",
                    (user_id, ttl_days),
                )
            ).fetchall()
        return frozenset(r["place_id"] for r in rows)

    async def recent_reviews(self, place_id: UUID, limit: int = 5) -> list[ReviewRow]:
        async with self._pool.connection() as conn:
            rows = await (
                await conn.execute(
                    """SELECT rating, review_text, created_at FROM user_interactions
                       WHERE place_id = %s AND interaction_type = 'review'
                         AND review_text IS NOT NULL
                       ORDER BY created_at DESC LIMIT %s""",
                    (place_id, limit),
                )
            ).fetchall()
        return [ReviewRow(**r) for r in rows]
