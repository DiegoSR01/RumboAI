"""Caché persistente de explicaciones RAG (sobrevive reinicios y comparte entre réplicas)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from app.db.pool import DbPool


@dataclass(frozen=True, slots=True)
class CachedExplanation:
    text: str
    model: str


class ExplanationCacheRepository:
    def __init__(self, pool: DbPool) -> None:
        self._pool = pool

    async def get_many(self, keys: Sequence[str], ttl_s: int) -> dict[str, CachedExplanation]:
        if not keys:
            return {}
        async with self._pool.connection() as conn:
            rows = await (
                await conn.execute(
                    """SELECT cache_key, explanation, model FROM explanation_cache
                       WHERE cache_key = ANY(%s)
                         AND created_at > NOW() - make_interval(secs => %s)""",
                    (list(keys), ttl_s),
                )
            ).fetchall()
        return {r["cache_key"]: CachedExplanation(r["explanation"], r["model"]) for r in rows}

    async def put_many(self, items: Sequence[tuple[str, UUID, str, str]]) -> None:
        """``items``: (cache_key, place_id, texto, modelo)."""
        if not items:
            return
        async with self._pool.connection() as conn, conn.cursor() as cur:
            await cur.executemany(
                """INSERT INTO explanation_cache (cache_key, place_id, explanation, model)
                   VALUES (%s, %s, %s, %s)
                   ON CONFLICT (cache_key) DO UPDATE
                   SET explanation = EXCLUDED.explanation, model = EXCLUDED.model,
                       created_at = NOW()""",
                list(items),
            )
