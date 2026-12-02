"""Repositorio de perfiles de usuario y sus vectores de preferencia."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb

from app.db.pool import DbPool
from app.domain.vectors import Vector

# (base, implicit) → (nuevo_implicit, efectivo)
VectorUpdate = Callable[[Vector | None, Vector | None], tuple[Vector | None, Vector | None]]


@dataclass(frozen=True, slots=True)
class ProfileRow:
    user_id: UUID
    preferences: dict[str, Any]
    preference_embedding: Vector | None
    has_base: bool
    has_implicit: bool


class ProfilesRepository:
    def __init__(self, pool: DbPool) -> None:
        self._pool = pool

    async def ensure(self, user_id: UUID) -> None:
        async with self._pool.connection() as conn:
            await conn.execute(
                "INSERT INTO user_profiles (user_id) VALUES (%s) ON CONFLICT DO NOTHING",
                (user_id,),
            )

    async def get(self, user_id: UUID) -> ProfileRow | None:
        async with self._pool.connection() as conn:
            row = await (
                await conn.execute(
                    """SELECT user_id, preferences_json, preference_embedding,
                              base_embedding IS NOT NULL AS has_base,
                              implicit_embedding IS NOT NULL AS has_implicit
                       FROM user_profiles WHERE user_id = %s""",
                    (user_id,),
                )
            ).fetchone()
        if row is None:
            return None
        return ProfileRow(
            user_id=row["user_id"],
            preferences=row["preferences_json"] or {},
            preference_embedding=row["preference_embedding"],
            has_base=row["has_base"],
            has_implicit=row["has_implicit"],
        )

    async def save_preferences(
        self, user_id: UUID, preferences: dict[str, Any], base: Vector | None, update: VectorUpdate
    ) -> None:
        """Guarda gustos explícitos + vector base y recalcula el efectivo (atómico)."""
        async with self._pool.connection() as conn, conn.transaction():
            await conn.execute(
                """INSERT INTO user_profiles (user_id, preferences_json, base_embedding)
                   VALUES (%s, %s, %s)
                   ON CONFLICT (user_id) DO UPDATE
                   SET preferences_json = EXCLUDED.preferences_json,
                       base_embedding = EXCLUDED.base_embedding""",
                (user_id, Jsonb(preferences), base),
            )
            await self._apply(conn, user_id, update)

    async def update_vectors(self, user_id: UUID, update: VectorUpdate) -> None:
        """Lectura-modificación-escritura de los vectores bajo ``SELECT … FOR UPDATE``."""
        async with self._pool.connection() as conn, conn.transaction():
            await self._apply(conn, user_id, update)

    @staticmethod
    async def _apply(conn: Any, user_id: UUID, update: VectorUpdate) -> None:
        row = await (
            await conn.execute(
                """SELECT base_embedding, implicit_embedding FROM user_profiles
                   WHERE user_id = %s FOR UPDATE""",
                (user_id,),
            )
        ).fetchone()
        if row is None:
            return
        implicit, effective = update(row["base_embedding"], row["implicit_embedding"])
        await conn.execute(
            """UPDATE user_profiles SET implicit_embedding = %s, preference_embedding = %s
               WHERE user_id = %s""",
            (implicit, effective, user_id),
        )
