from __future__ import annotations

from collections.abc import AsyncIterator
from uuid import uuid4

import httpx
import pytest_asyncio

from app.api.container import Container, build_container
from app.core.config import Settings
from app.db.pool import DbPool
from app.etl.demo import CENTER, demo_elements
from app.etl.pipeline import run_ingest
from app.main import create_app
from app.repositories.places import PlacesRepository
from app.services.embeddings import HashingEmbedder
from tests.conftest import TEST_DATABASE_URL, TEST_JWT_SECRET, make_token

ORIGIN = {"lat": CENTER[0], "lon": CENTER[1]}


def make_settings(**overrides: object) -> Settings:
    base: dict[str, object] = {
        "environment": "test",
        "database_url": TEST_DATABASE_URL or "",
        "jwt_secret": TEST_JWT_SECRET,
        "embedding_provider": "hashing",
        "llm_provider": "none",
        "log_level": "WARNING",
    }
    base.update(overrides)
    return Settings(**base)  # type: ignore[arg-type]


@pytest_asyncio.fixture
async def seeded(clean_db: DbPool, embedder: HashingEmbedder) -> DbPool:
    await run_ingest(elements=demo_elements(), repo=PlacesRepository(clean_db), embedder=embedder)
    return clean_db


@pytest_asyncio.fixture
async def container(seeded: DbPool, embedder: HashingEmbedder) -> Container:
    return build_container(make_settings(), seeded, embedder)


@pytest_asyncio.fixture
async def client(container: Container) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(container.settings, container)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest_asyncio.fixture
async def auth() -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(str(uuid4()))}"}
