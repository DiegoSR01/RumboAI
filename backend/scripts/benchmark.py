"""Benchmark de RNF-01: latencia del motor híbrido (sin LLM) con N lugares sintéticos.

    python scripts/benchmark.py postgresql://rumbo:rumbo@localhost/rumbo_bench --places 50000

Crea (si hace falta) lugares aleatorios alrededor de Toluca con embeddings normalizados,
ejecuta consultas variadas a través del servicio real (SQL + scoring + MMR) y reporta
p50/p95/p99 por modo. La base indicada se TRUNCA: usa una base dedicada.
"""

from __future__ import annotations

import argparse
import asyncio
import random
import statistics
import time

import numpy as np

from app.api.container import build_container
from app.core.config import Settings
from app.db.migrate import migrate
from app.db.pool import create_pool
from app.schemas.recommendations import RecommendationRequest
from app.services.embeddings import HashingEmbedder

CENTER = (19.2925, -99.6569)
CATEGORIES = ["restaurant", "cafe", "bar", "museum", "gallery", "attraction", "park"]
QUERIES = [
    "cafetería tranquila para trabajar con buen espresso",
    "museo de historia para ir en familia",
    "tacos de madrugada",
    "comida vegana con terraza",
    None,
]


async def seed(pool, n: int, dim: int) -> None:  # type: ignore[no-untyped-def]
    rng = np.random.default_rng(42)
    async with pool.connection() as conn:
        await conn.execute("TRUNCATE places CASCADE")
        async with (
            conn.cursor() as cur,
            cur.copy(
                "COPY places (osm_id, name, category, location, tags, embedding, needs_reembed) "
                "FROM STDIN"
            ) as copy,
        ):
            for i in range(n):
                lat = CENTER[0] + rng.normal(0, 0.08)
                lon = CENTER[1] + rng.normal(0, 0.08)
                cat = CATEGORIES[i % len(CATEGORIES)]
                vec = rng.normal(size=dim).astype(np.float32)
                vec /= np.linalg.norm(vec)
                emb = "[" + ",".join(f"{x:.5f}" for x in vec) + "]"
                await copy.write_row(
                    (i * 10 + 1, f"Lugar {i}", cat, f"SRID=4326;POINT({lon} {lat})",
                     [f"category:{cat}"], emb, False)
                )  # fmt: skip
        await conn.execute("ANALYZE places")


def pct(values: list[float], q: float) -> float:
    return statistics.quantiles(values, n=100)[int(q) - 1]


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("database_url")
    ap.add_argument("--places", type=int, default=50_000)
    ap.add_argument("--runs", type=int, default=200)
    ap.add_argument("--skip-seed", action="store_true")
    args = ap.parse_args()

    migrate(args.database_url)
    settings = Settings(
        database_url=args.database_url,
        embedding_provider="hashing",
        llm_provider="none",
        log_level="WARNING",
    )
    pool = create_pool(args.database_url, max_size=4)
    await pool.open()
    embedder = HashingEmbedder(settings.embedding_dim)
    if not args.skip_seed:
        t0 = time.perf_counter()
        await seed(pool, args.places, settings.embedding_dim)
        print(f"Sembrados {args.places} lugares en {time.perf_counter() - t0:.1f} s")

    container = build_container(settings, pool, embedder)
    rnd = random.Random(7)  # noqa: S311 — datos sintéticos
    results: dict[str, list[float]] = {"radius_5km": [], "radius_25km": [], "city": []}
    for i in range(args.runs):
        mode = list(results)[i % 3]
        req = RecommendationRequest(
            lat=CENTER[0] + rnd.uniform(-0.05, 0.05),
            lon=CENTER[1] + rnd.uniform(-0.05, 0.05),
            query=rnd.choice(QUERIES) if mode != "city" else rnd.choice(QUERIES[:-1]),
            radius_m={"radius_5km": 5000, "radius_25km": 25000}.get(mode),
            explore_city=mode == "city",
            limit=10,
        )
        t0 = time.perf_counter()
        await container.recommender.recommend(req, None)
        results[mode].append((time.perf_counter() - t0) * 1000)
    await pool.close()

    print(f"{'modo':<12} {'p50':>8} {'p95':>8} {'p99':>8}  (ms, {args.runs // 3} consultas c/u)")
    for mode, vals in results.items():
        print(f"{mode:<12} {pct(vals, 50):8.1f} {pct(vals, 95):8.1f} {pct(vals, 99):8.1f}")


if __name__ == "__main__":
    asyncio.run(main())
