"""Fuente primaria geoespacial: OpenStreetMap vía Overpass API."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import httpx

from app.etl.sources.http import request_with_retry

log = logging.getLogger(__name__)

DEFAULT_ENDPOINTS: tuple[str, ...] = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
)

# Filtros alineados con app.etl.normalize._CATEGORY_RULES
_SELECTORS: tuple[str, ...] = (
    '["amenity"~"^(restaurant|fast_food|food_court|cafe|bar|pub|biergarten|arts_centre)$"]',
    '["tourism"~"^(museum|gallery|attraction|viewpoint)$"]',
    '["historic"~"^(monument|castle|church|archaeological_site)$"]',
    '["leisure"~"^(park|garden)$"]',
)


@dataclass(frozen=True, slots=True)
class BBox:
    south: float
    west: float
    north: float
    east: float

    def __str__(self) -> str:
        return f"{self.south},{self.west},{self.north},{self.east}"


def build_query(bbox: BBox, timeout_s: int = 180) -> str:
    """Consulta QL: nodos y ways con nombre; ``out center`` da un punto para polígonos."""
    body = "\n".join(f'  nwr{sel}["name"]({bbox});' for sel in _SELECTORS)
    return f"[out:json][timeout:{timeout_s}];\n(\n{body}\n);\nout center tags;"


async def fetch_elements(
    client: httpx.AsyncClient,
    bbox: BBox,
    endpoints: Sequence[str] = DEFAULT_ENDPOINTS,
) -> list[dict[str, Any]]:
    query = build_query(bbox)
    last_error: Exception | None = None
    for endpoint in endpoints:  # failover entre espejos públicos
        try:
            resp = await request_with_retry(client, "POST", endpoint, data={"data": query})
            elements: list[dict[str, Any]] = resp.json().get("elements", [])
            log.info("overpass fetched", extra={"endpoint": endpoint, "elements": len(elements)})
            return elements
        except (httpx.HTTPError, ValueError) as exc:  # ValueError: espejo devolvió HTML/no-JSON
            last_error = exc
            log.warning("overpass endpoint failed", extra={"endpoint": endpoint, "error": str(exc)})
    raise RuntimeError(f"Todos los endpoints de Overpass fallaron: {last_error}")
