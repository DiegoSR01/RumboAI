"""Fixtures compartidas.

Las pruebas de integración usan una base PostgreSQL real con PostGIS + pgvector apuntada
por ``TEST_DATABASE_URL``; si no está definida se omiten (los tests unitarios siempre corren).
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio

from app.db.migrate import migrate
from app.db.pool import DbPool, create_pool
from app.services.embeddings import HashingEmbedder

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")

TABLES = (
    "covered_tiles",
    "explanation_cache",
    "collection_items",
    "collections",
    "user_interactions",
    "user_profiles",
    "places",
)


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if TEST_DATABASE_URL:
        return
    skip = pytest.mark.skip(reason="TEST_DATABASE_URL no definida")
    for item in items:
        if "integration" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(scope="session")
def embedder() -> HashingEmbedder:
    return HashingEmbedder(384)


@pytest_asyncio.fixture(scope="session")
async def pool() -> AsyncIterator[DbPool]:
    assert TEST_DATABASE_URL
    migrate(TEST_DATABASE_URL)
    p = create_pool(TEST_DATABASE_URL, max_size=5)
    await p.open()
    yield p
    await p.close()


@pytest_asyncio.fixture
async def clean_db(pool: DbPool) -> DbPool:
    async with pool.connection() as conn:
        await conn.execute(f"TRUNCATE {', '.join(TABLES)} CASCADE")
    return pool


# --------------------------------------------------------------------------- API


TEST_JWT_SECRET = "test-secret-with-at-least-32-bytes-of-entropy!"


def make_token(user_id: str, *, secret: str = TEST_JWT_SECRET, expires_in: int = 3600) -> str:
    import time

    import jwt

    now = int(time.time())
    claims = {"sub": user_id, "aud": "authenticated", "iat": now, "exp": now + expires_in}
    return jwt.encode(claims, secret, algorithm="HS256")
