"""Repositorio de celdas cubiertas (cobertura geográfica bajo demanda)."""

from __future__ import annotations

from collections.abc import Sequence

from app.db.pool import DbPool


class CoverageRepository:
    def __init__(self, pool: DbPool) -> None:
        self._pool = pool

    async def covered(self, keys: Sequence[str], max_age_days: int) -> set[str]:
        if not keys:
            return set()
        async with self._pool.connection() as conn:
            rows = await (
                await conn.execute(
                    """SELECT tile FROM covered_tiles WHERE tile = ANY(%s)
                       AND fetched_at > NOW() - make_interval(days => %s)""",
                    (list(keys), max_age_days),
                )
            ).fetchall()
        return {r["tile"] for r in rows}

    async def mark(self, keys: Sequence[str], places: int) -> None:
        if not keys:
            return
        per_tile = places // len(keys)
        async with self._pool.connection() as conn, conn.cursor() as cur:
            await cur.executemany(
                """INSERT INTO covered_tiles (tile, places) VALUES (%s, %s)
                   ON CONFLICT (tile) DO UPDATE
                   SET places = EXCLUDED.places, fetched_at = NOW()""",
                [(k, per_tile) for k in keys],
            )
