"""Repositorio de lugares: persistencia idempotente y consulta híbrida PostGIS + pgvector."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from psycopg import sql
from psycopg.types.json import Jsonb

from app.db.pool import DbPool
from app.domain.models import PlaceCandidate, PlaceRecord
from app.domain.vectors import Vector

_PROJECTION = sql.SQL(
    """
    p.id, p.name, p.category, p.subcategory, p.brand, p.description, p.address,
    p.tags, p.metadata, p.avg_rating::float8 AS avg_rating, p.rating_count,
    ST_Y(p.location::geometry) AS lat, ST_X(p.location::geometry) AS lon
    """
)

_ORIGIN = sql.SQL("ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326)::geography")


@dataclass(frozen=True, slots=True)
class CandidateQuery:
    lat: float
    lon: float
    query_vector: Vector | None
    radius_m: float | None  # None ⇒ modo "Explorar ciudad completa" (RN-02)
    categories: Sequence[str] | None = None
    required_tags: Sequence[str] | None = None
    limit: int = 200
    semantic_weight: float = 0.4
    proximity_weight: float = 0.3
    half_life_m: float = 1500.0


@dataclass(frozen=True, slots=True)
class UpsertStats:
    inserted: int
    updated: int


@dataclass(frozen=True, slots=True)
class ReembedRow:
    id: UUID
    name: str
    category: str
    address: str | None
    description: str | None
    tags: list[str]
    metadata: dict[str, Any]
    reviews: list[str]


class PlacesRepository:
    def __init__(self, pool: DbPool) -> None:
        self._pool = pool

    # ------------------------------------------------------------------ lectura

    async def candidates(self, q: CandidateQuery) -> list[PlaceCandidate]:
        """Una sola consulta: filtro duro espacial + similitud + pre-ranking (RF-05).

        * Con radio → ``ST_DWithin`` (índice GIST) y pre-orden por
          ``w_sem·coseno + w_prox·decaimiento``; el score canónico se calcula después.
        * Sin radio → con vector, ``ORDER BY embedding <=> q`` (índice HNSW);
          sin vector, vecino más cercano ``<->`` (índice GIST KNN).
        """
        params: dict[str, Any] = {
            "lat": q.lat,
            "lon": q.lon,
            "qv": q.query_vector,
            "radius": q.radius_m,
            "categories": list(q.categories) if q.categories else None,
            "required": list(q.required_tags) if q.required_tags else None,
            "limit": q.limit,
            "w_sem": q.semantic_weight,
            "w_prox": q.proximity_weight,
            "decay": math.log(2) / q.half_life_m,
        }
        has_vec = q.query_vector is not None
        similarity = (
            sql.SQL("1 - (p.embedding <=> %(qv)s::vector)") if has_vec else sql.SQL("NULL::float8")
        )
        distance = sql.SQL("ST_Distance(p.location, {origin})").format(origin=_ORIGIN)

        filters: list[sql.Composable] = [sql.SQL("TRUE")]
        if q.radius_m is not None:
            filters.append(sql.SQL("ST_DWithin(p.location, {o}, %(radius)s)").format(o=_ORIGIN))
        if q.categories:
            filters.append(sql.SQL("p.category = ANY(%(categories)s)"))
        if q.required_tags:
            filters.append(sql.SQL("p.tags @> %(required)s::text[]"))
        if has_vec and q.radius_m is None:
            filters.append(sql.SQL("p.embedding IS NOT NULL"))  # necesario para usar HNSW

        order: sql.Composable
        inner_order: sql.Composable
        if q.radius_m is not None:
            order = sql.SQL(
                "%(w_sem)s * COALESCE(similarity, 0) + %(w_prox)s * exp(-%(decay)s * distance_m) DESC"
            )
            inner_order = sql.SQL("")
        elif has_vec:
            order = sql.SQL("similarity DESC")
            inner_order = sql.SQL("ORDER BY p.embedding <=> %(qv)s::vector LIMIT %(limit)s")
        else:
            order = sql.SQL("distance_m ASC")
            inner_order = sql.SQL("ORDER BY p.location <-> {o} LIMIT %(limit)s").format(o=_ORIGIN)

        query = sql.SQL(
            """
            SELECT * FROM (
                SELECT {proj}, {dist} AS distance_m, {sim} AS similarity
                FROM places p
                WHERE {where}
                {inner_order}
            ) c
            ORDER BY {order}
            LIMIT %(limit)s
            """
        ).format(
            proj=_PROJECTION,
            dist=distance,
            sim=similarity,
            where=sql.SQL(" AND ").join(filters),
            inner_order=inner_order,
            order=order,
        )
        async with self._pool.connection() as conn:
            rows = await (await conn.execute(query, params)).fetchall()
        return [row_to_candidate(r) for r in rows]

    async def get_many(
        self, ids: Sequence[UUID], origin: tuple[float, float] | None = None
    ) -> list[PlaceCandidate]:
        """Lugares por id preservando el orden; distancia calculada si se da ``(lat, lon)``."""
        if not ids:
            return []
        distance = (
            sql.SQL("ST_Distance(p.location, {o})").format(o=_ORIGIN)
            if origin
            else sql.SQL("0::float8")
        )
        query = sql.SQL(
            "SELECT {proj}, {dist} AS distance_m, NULL::float8 AS similarity "
            "FROM places p WHERE p.id = ANY(%(ids)s)"
        ).format(proj=_PROJECTION, dist=distance)
        lat, lon = origin or (0.0, 0.0)
        async with self._pool.connection() as conn:
            rows = await (
                await conn.execute(query, {"ids": list(ids), "lat": lat, "lon": lon})
            ).fetchall()
        by_id = {r["id"]: row_to_candidate(r) for r in rows}
        return [by_id[i] for i in ids if i in by_id]

    async def get(self, place_id: UUID) -> dict[str, Any] | None:
        query = sql.SQL("SELECT {proj}, p.updated_at FROM places p WHERE p.id = %(id)s").format(
            proj=_PROJECTION
        )
        async with self._pool.connection() as conn:
            return await (await conn.execute(query, {"id": place_id})).fetchone()

    async def embedding(self, place_id: UUID) -> Vector | None:
        async with self._pool.connection() as conn:
            row = await (
                await conn.execute("SELECT embedding FROM places WHERE id = %s", (place_id,))
            ).fetchone()
        return None if row is None else row["embedding"]

    async def exists(self, place_id: UUID) -> bool:
        async with self._pool.connection() as conn:
            row = await (
                await conn.execute("SELECT 1 FROM places WHERE id = %s", (place_id,))
            ).fetchone()
        return row is not None

    async def count(self) -> int:
        async with self._pool.connection() as conn:
            row = await (await conn.execute("SELECT count(*) AS n FROM places")).fetchone()
        return int(row["n"]) if row else 0

    # ---------------------------------------------------------------- escritura

    async def upsert(self, records: Sequence[tuple[PlaceRecord, str]]) -> UpsertStats:
        """UPSERT idempotente por ``osm_id``. Marca re-embedding sólo si cambió el contenido."""
        if not records:
            return UpsertStats(0, 0)
        query = """
            INSERT INTO places (osm_id, name, category, subcategory, brand, description, address,
                                location, tags, metadata, content_hash, needs_reembed)
            VALUES (%(osm_id)s, %(name)s, %(category)s, %(subcategory)s, %(brand)s,
                    %(description)s, %(address)s,
                    ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326)::geography,
                    %(tags)s, %(metadata)s, %(hash)s, TRUE)
            ON CONFLICT (osm_id) DO UPDATE SET
                name = EXCLUDED.name,
                category = EXCLUDED.category,
                subcategory = EXCLUDED.subcategory,
                brand = EXCLUDED.brand,
                description = COALESCE(EXCLUDED.description, places.description),
                address = EXCLUDED.address,
                location = EXCLUDED.location,
                tags = EXCLUDED.tags,
                metadata = EXCLUDED.metadata,
                needs_reembed = places.needs_reembed
                    OR places.embedding IS NULL
                    OR places.content_hash IS DISTINCT FROM EXCLUDED.content_hash,
                content_hash = EXCLUDED.content_hash
            RETURNING (xmax = 0) AS inserted
        """
        inserted = 0
        async with self._pool.connection() as conn, conn.transaction(), conn.cursor() as cur:
            # executemany en modo pipeline: un solo viaje de red para miles de filas.
            await cur.executemany(
                query, [_record_params(rec, digest) for rec, digest in records], returning=True
            )
            while True:
                row = await cur.fetchone()
                inserted += bool(row and row["inserted"])
                if not cur.nextset():
                    break
        return UpsertStats(inserted=inserted, updated=len(records) - inserted)

    async def existing_neighbors(
        self, records: Sequence[PlaceRecord], radius_m: float
    ) -> dict[int, list[tuple[int | None, str, float, float]]]:
        """Para cada ``osm_id`` entrante, lugares ya persistidos (con otro osm_id) a < radio.

        Una sola consulta con ``unnest`` + ``ST_DWithin`` (RN-07 contra la base).
        """
        if not records:
            return {}
        query = """
            SELECT i.osm_id AS incoming, p.osm_id, p.name,
                   ST_Y(p.location::geometry) AS lat, ST_X(p.location::geometry) AS lon
            FROM unnest(%(ids)s::bigint[], %(lats)s::float8[], %(lons)s::float8[])
                 AS i(osm_id, lat, lon)
            JOIN places p
              ON ST_DWithin(p.location,
                            ST_SetSRID(ST_MakePoint(i.lon, i.lat), 4326)::geography, %(r)s)
             AND p.osm_id IS DISTINCT FROM i.osm_id
        """
        params = {
            "ids": [r.osm_id for r in records],
            "lats": [r.lat for r in records],
            "lons": [r.lon for r in records],
            "r": radius_m,
        }
        out: dict[int, list[tuple[int | None, str, float, float]]] = {}
        async with self._pool.connection() as conn:
            for row in await (await conn.execute(query, params)).fetchall():
                out.setdefault(row["incoming"], []).append(
                    (row["osm_id"], row["name"], row["lat"], row["lon"])
                )
        return out

    async def pending_reembed(self, limit: int) -> list[ReembedRow]:
        query = """
            SELECT p.id, p.name, p.category, p.address, p.description, p.tags, p.metadata,
                   COALESCE(r.reviews, '{}') AS reviews
            FROM places p
            LEFT JOIN LATERAL (
                SELECT array_agg(review_text ORDER BY created_at DESC) AS reviews
                FROM (SELECT review_text, created_at FROM user_interactions
                      WHERE place_id = p.id AND interaction_type = 'review'
                        AND review_text IS NOT NULL
                      ORDER BY created_at DESC LIMIT 5) recent
            ) r ON TRUE
            WHERE p.needs_reembed
            ORDER BY p.updated_at
            LIMIT %s
        """
        async with self._pool.connection() as conn:
            rows = await (await conn.execute(query, (limit,))).fetchall()
        return [ReembedRow(**r) for r in rows]

    async def set_embeddings(self, items: Sequence[tuple[UUID, Vector]]) -> None:
        async with self._pool.connection() as conn, conn.cursor() as cur:
            await cur.executemany(
                "UPDATE places SET embedding = %s, needs_reembed = FALSE WHERE id = %s",
                [(vec, pid) for pid, vec in items],
            )

    async def mark_reembed(self, place_id: UUID) -> None:
        async with self._pool.connection() as conn:
            await conn.execute("UPDATE places SET needs_reembed = TRUE WHERE id = %s", (place_id,))

    async def refresh_rating(self, place_id: UUID) -> None:
        """Recalcula la valoración interna a partir de la última calificación de cada usuario."""
        query = """
            UPDATE places p SET avg_rating = COALESCE(s.avg, 0), rating_count = COALESCE(s.n, 0)
            FROM (
                SELECT round(avg(rating)::numeric, 2) AS avg, count(*) AS n FROM (
                    SELECT DISTINCT ON (user_id) rating FROM user_interactions
                    WHERE place_id = %(id)s AND rating IS NOT NULL
                    ORDER BY user_id, created_at DESC
                ) latest
            ) s
            WHERE p.id = %(id)s
        """
        async with self._pool.connection() as conn:
            await conn.execute(query, {"id": place_id})


def row_to_candidate(row: dict[str, Any]) -> PlaceCandidate:
    return PlaceCandidate(
        id=row["id"],
        name=row["name"],
        category=row["category"],
        subcategory=row["subcategory"],
        brand=row["brand"],
        description=row["description"],
        address=row["address"],
        lat=row["lat"],
        lon=row["lon"],
        distance_m=float(row["distance_m"]),
        similarity=None if row["similarity"] is None else float(row["similarity"]),
        tags=frozenset(row["tags"] or ()),
        metadata=row["metadata"] or {},
        avg_rating=float(row["avg_rating"]),
        rating_count=int(row["rating_count"]),
    )


def _record_params(rec: PlaceRecord, digest: str) -> dict[str, Any]:
    return {
        "osm_id": rec.osm_id,
        "name": rec.name,
        "category": rec.category,
        "subcategory": rec.subcategory,
        "brand": rec.brand,
        "description": rec.description,
        "address": rec.address,
        "lat": rec.lat,
        "lon": rec.lon,
        "tags": list(rec.tags),
        "metadata": Jsonb(rec.metadata),
        "hash": digest,
    }
