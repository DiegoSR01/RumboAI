"""Geocodificación mundial con Photon (OpenStreetMap, sin API key).

Photon está pensado para autocompletar mientras se escribe (a diferencia de Nominatim,
cuya política lo prohíbe). Las respuestas se cachean en memoria y las llamadas salen
siempre del backend con un User-Agent identificable, nunca desde el navegador.
"""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from typing import Any

import httpx

from app.core.cache import TTLCache
from app.etl.sources.http import make_client

log = logging.getLogger(__name__)

PHOTON_URL = "https://photon.komoot.io"
CACHE_TTL_S = 24 * 3600

# Tipos de resultado de Photon → radio de búsqueda sugerido (m) al elegirlo como destino.
_RADIUS_BY_TYPE = {
    "house": 1_000, "street": 1_500, "locality": 2_000, "district": 3_000,
    "city": 5_000, "county": 15_000, "state": 25_000, "country": 25_000,
}  # fmt: skip


@dataclass(frozen=True, slots=True)
class GeoResult:
    name: str
    label: str
    lat: float
    lon: float
    kind: str
    country: str | None
    radius_m: int

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _feature_to_result(feature: dict[str, Any]) -> GeoResult | None:
    props = feature.get("properties") or {}
    coords = (feature.get("geometry") or {}).get("coordinates") or []
    name = props.get("name") or props.get("street") or props.get("city")
    if not name or len(coords) != 2:
        return None
    context = [props.get(k) for k in ("district", "city", "state", "country")]
    parts: list[str] = [name]
    for c in context:
        if c and c not in parts:
            parts.append(c)
    kind = str(props.get("type") or props.get("osm_value") or "place")
    return GeoResult(
        name=name,
        label=", ".join(parts[:4]),
        lat=float(coords[1]),
        lon=float(coords[0]),
        kind=kind,
        country=props.get("country"),
        radius_m=_RADIUS_BY_TYPE.get(kind, 2_000),
    )


class GeocodingService:
    def __init__(self, client: httpx.AsyncClient | None = None, base_url: str = PHOTON_URL) -> None:
        self._client = client or make_client(timeout=httpx.Timeout(8.0, connect=4.0))
        self._base = base_url.rstrip("/")
        self._cache: TTLCache[list[GeoResult]] = TTLCache(5_000, CACHE_TTL_S)

    async def search(
        self, query: str, *, near: tuple[float, float] | None = None, limit: int = 6
    ) -> list[GeoResult]:
        q = " ".join(query.split())[:120]
        if len(q) < 2:
            return []
        key = f"s|{q.lower()}|{near and (round(near[0], 1), round(near[1], 1))}|{limit}"
        params: dict[str, Any] = {"q": q, "limit": limit, "lang": "en"}
        if near:
            params.update(lat=near[0], lon=near[1])
        return await self._cached(key, "/api/", params)

    async def reverse(self, lat: float, lon: float) -> GeoResult | None:
        key = f"r|{round(lat, 3)}|{round(lon, 3)}"
        results = await self._cached(key, "/reverse", {"lat": lat, "lon": lon, "lang": "en"})
        return results[0] if results else None

    async def _cached(self, key: str, path: str, params: dict[str, Any]) -> list[GeoResult]:
        hit = self._cache.get(key)
        if hit is not None:
            return hit
        try:
            resp = await self._client.get(f"{self._base}{path}", params=params)
            resp.raise_for_status()
            features = resp.json().get("features", [])
        except (httpx.HTTPError, ValueError) as exc:
            log.warning("geocoding failed", extra={"error": str(exc)})
            return []  # sin caché: se reintenta en la próxima petición
        results = [r for f in features if (r := _feature_to_result(f)) is not None]
        self._cache.set(key, results)
        return results

    async def aclose(self) -> None:
        await self._client.aclose()
