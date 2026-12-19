"""Caso de uso: cobertura mundial bajo demanda.

Cuando alguien busca en un lugar que el sistema aún no conoce (Kioto, Medellín, un pueblo
de Oaxaca…), ``ensure`` explora en vivo esa zona en OpenStreetMap, la normaliza, deduplica,
vectoriza y guarda — con el mismo pipeline del ETL — y marca sus celdas como cubiertas.

* Sólo se exploran las celdas faltantes, dentro de un radio acotado (``explore_radius_m``),
  para que la primera visita tarde segundos y no minutos.
* El enriquecimiento con Wikidata/Wikipedia (descripciones e imágenes) corre en segundo
  plano: la respuesta no lo espera.
* Un candado por celda evita que dos visitantes simultáneos exploren la misma zona dos veces.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import asdict, dataclass
from functools import partial
from typing import Any, Literal

import httpx

from app.core.config import Settings
from app.domain.tiles import tiles_for_radius, union_bbox
from app.etl.pipeline import run_ingest
from app.etl.sources.overpass import BBox, fetch_elements
from app.etl.sources.wikidata import fetch_enrichment
from app.repositories.coverage import CoverageRepository
from app.repositories.places import PlacesRepository
from app.services.embeddings import Embedder

log = logging.getLogger(__name__)

CoverageStatus = Literal["covered", "explored", "unavailable"]


@dataclass(frozen=True, slots=True)
class CoverageResult:
    status: CoverageStatus
    tiles: int
    explored_tiles: int
    places_added: int
    seconds: float

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class CoverageService:
    def __init__(
        self,
        coverage: CoverageRepository,
        places: PlacesRepository,
        embedder: Embedder,
        http: httpx.AsyncClient,
        settings: Settings,
    ) -> None:
        self._coverage = coverage
        self._places = places
        self._embedder = embedder
        self._http = http
        self._radius = settings.explore_radius_m
        self._max_age = settings.coverage_max_age_days
        self._locks: dict[str, asyncio.Lock] = {}
        self._background: set[asyncio.Task[Any]] = set()

    def tiles(self, lat: float, lon: float, radius_m: float) -> list[str]:
        return tiles_for_radius(lat, lon, min(radius_m, self._radius))

    async def needs_exploration(self, lat: float, lon: float, radius_m: float) -> bool:
        return bool(await self._missing(self.tiles(lat, lon, radius_m)))

    async def ensure(self, lat: float, lon: float, radius_m: float) -> CoverageResult:
        started = time.perf_counter()
        keys = self.tiles(lat, lon, radius_m)
        missing = await self._missing(keys)
        if not missing:
            return CoverageResult("covered", len(keys), 0, 0, 0.0)

        locks = [self._locks.setdefault(k, asyncio.Lock()) for k in sorted(missing)]
        for lock in locks:  # orden fijo ⇒ sin interbloqueos
            await lock.acquire()
        try:
            missing = await self._missing(missing)  # otro visitante pudo cubrirlas ya
            if not missing:
                return self._result("covered", keys, [], 0, started)
            south, west, north, east = union_bbox(missing)
            try:
                elements = await fetch_elements(self._http, BBox(south, west, north, east))
            except RuntimeError as exc:
                log.warning("explore failed", extra={"error": str(exc), "tiles": missing})
                return self._result("unavailable", keys, [], 0, started)
            stats = await run_ingest(elements=elements, repo=self._places, embedder=self._embedder)
            await self._coverage.mark(missing, stats.inserted + stats.updated)
            self._enrich_later(elements)
            return self._result("explored", keys, missing, stats.inserted, started)
        finally:
            for lock in locks:
                lock.release()

    async def _missing(self, keys: list[str]) -> list[str]:
        covered = await self._coverage.covered(keys, self._max_age)
        return [k for k in keys if k not in covered]

    def _enrich_later(self, elements: list[dict[str, Any]]) -> None:
        if not any((e.get("tags") or {}).get("wikidata") for e in elements):
            return

        async def job() -> None:
            try:
                await run_ingest(
                    elements=elements,
                    repo=self._places,
                    embedder=self._embedder,
                    fetch_enrichment=partial(fetch_enrichment, self._http),
                )
            except Exception:
                log.warning("background enrichment failed", exc_info=True)

        task = asyncio.create_task(job())
        self._background.add(task)
        task.add_done_callback(self._background.discard)

    @staticmethod
    def _result(
        status: CoverageStatus, keys: list[str], explored: list[str], added: int, started: float
    ) -> CoverageResult:
        return CoverageResult(
            status, len(keys), len(explored), added, round(time.perf_counter() - started, 2)
        )
