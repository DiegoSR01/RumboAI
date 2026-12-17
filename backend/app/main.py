"""Punto de entrada de la API (``uvicorn app.main:app``)."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.api.container import Container, build_container
from app.api.routers import catalog, health, me, places, recommendations
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.db.migrate import migrate
from app.db.pool import create_pool
from app.llm.client import build_llm
from app.observability.telemetry import build_telemetry
from app.services.embeddings import get_embedder

log = logging.getLogger(__name__)


def create_app(settings: Settings | None = None, container: Container | None = None) -> FastAPI:
    """Fábrica de la app. Si se inyecta ``container`` (tests), no se gestiona el ciclo de vida."""
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if container is not None:
            yield
            return
        migrate(settings.database_url)
        pool = create_pool(
            settings.database_url, min_size=settings.db_pool_min, max_size=settings.db_pool_max
        )
        await pool.open()
        embedder = get_embedder(settings)  # carga el modelo una vez al arrancar
        llm = build_llm(settings)
        app.state.container = build_container(
            settings, pool, embedder, llm=llm, telemetry=build_telemetry(settings)
        )
        log.info(
            "api ready",
            extra={"embedding_model": embedder.model_name, "llm": llm.model if llm else None},
        )
        try:
            yield
        finally:
            if llm is not None:
                await llm.aclose()
            await pool.close()

    app = FastAPI(
        title="RumboAI API",
        version="0.1.0",
        summary="Recomendador híbrido geoespacial + semántico con explicaciones RAG",
        lifespan=lifespan,
    )
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_origin_regex=settings.cors_origin_regex,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    if container is not None:
        app.state.container = container
    register_error_handlers(app)
    for router in (health, catalog, recommendations, places, me):
        app.include_router(router.router)
    return app


app = create_app()
