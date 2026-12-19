"""Geocodificación mundial sin API key: Photon y, si no responde, respaldos abiertos.

- Búsqueda: Photon (OSM, pensado para autocompletar) → Open-Meteo Geocoding (GeoNames,
  nombres en español como "Kioto" o "Nueva York").
- Inverso: Photon → Nominatim (una consulta por clic en "Buscar en esta zona", dentro de
  su política de uso; nunca se usa para autocompletar).

Las respuestas del proveedor principal se cachean en memoria; las de respaldo no, para
volver al principal en cuanto se recupere. Todo sale del backend con un User-Agent propio.
"""

from __future__ import annotations

import logging
import time
from dataclasses import asdict, dataclass
from typing import Any

import httpx

from app.core.cache import TTLCache
from app.etl.sources.http import make_client

log = logging.getLogger(__name__)

PHOTON_URL = "https://photon.komoot.io"
OPEN_METEO_URL = "https://geocoding-api.open-meteo.com"
NOMINATIM_URL = "https://nominatim.openstreetmap.org"
CACHE_TTL_S = 24 * 3600
PRIMARY_COOLDOWN_S = 300  # tras un fallo, Photon se salta 5 min para no frenar cada tecla

# Tipos de resultado de Photon → radio de búsqueda sugerido (m) al elegirlo como destino.
_RADIUS_BY_TYPE = {
    "house": 1_000, "street": 1_500, "locality": 2_000, "district": 3_000,
    "city": 5_000, "county": 15_000, "state": 25_000, "country": 25_000,
}  # fmt: skip


# Códigos de GeoNames (Open-Meteo) y tipos de Nominatim → tipos equivalentes de Photon.
_GEONAMES_KIND = {"PPLC": "city", "PPLA": "city", "PPLA2": "city", "PPL": "city",
                  "PPLX": "district", "ADM1": "state", "ADM2": "county", "PCLI": "country"}  # fmt: skip
_NOMINATIM_KIND = {"suburb": "district", "neighbourhood": "locality", "quarter": "locality",
                   "city_district": "district", "town": "city", "village": "locality",
                   "road": "street", "city": "city", "state": "state", "country": "country"}  # fmt: skip


class GeocodingUnavailable(Exception):
    """El proveedor no respondió (red, 5xx o JSON inválido)."""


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


def _label(parts: list[str | None]) -> str:
    seen: list[str] = []
    for p in parts:
        if p and p not in seen:
            seen.append(p)
    return ", ".join(seen[:4])


def _open_meteo_to_result(item: dict[str, Any]) -> GeoResult | None:
    name = item.get("name")
    if not name or item.get("latitude") is None or item.get("longitude") is None:
        return None
    kind = _GEONAMES_KIND.get(str(item.get("feature_code", "")), "locality")
    return GeoResult(
        name=name,
        label=_label([name, item.get("admin2"), item.get("admin1"), item.get("country")]),
        lat=float(item["latitude"]),
        lon=float(item["longitude"]),
        kind=kind,
        country=item.get("country"),
        radius_m=_RADIUS_BY_TYPE.get(kind, 2_000),
    )


def _nominatim_to_result(data: dict[str, Any]) -> GeoResult | None:
    addr = data.get("address") or {}
    if data.get("lat") is None or data.get("lon") is None:
        return None
    city = addr.get("city") or addr.get("town") or addr.get("village")
    area = addr.get("neighbourhood") or addr.get("suburb") or addr.get("quarter")
    name = area or city or data.get("name")
    if not name:
        return None
    kind = _NOMINATIM_KIND.get(str(data.get("addresstype", "")), "locality")
    return GeoResult(
        name=name,
        label=_label([name, city, addr.get("state"), addr.get("country")]),
        lat=float(data["lat"]),
        lon=float(data["lon"]),
        kind=kind,
        country=addr.get("country"),
        radius_m=_RADIUS_BY_TYPE.get(kind, 2_000),
    )


class GeocodingService:
    def __init__(
        self,
        client: httpx.AsyncClient | None = None,
        base_url: str = PHOTON_URL,
        *,
        search_fallback_url: str | None = OPEN_METEO_URL,
        reverse_fallback_url: str | None = NOMINATIM_URL,
    ) -> None:
        # IPv4 explícito: en algunos hosts (p. ej. Render) la ruta IPv6 a Photon no conecta.
        self._client = client or make_client(
            timeout=httpx.Timeout(8.0, connect=5.0),
            transport=httpx.AsyncHTTPTransport(local_address="0.0.0.0", retries=1),  # noqa: S104 (origen IPv4, no escucha)
        )
        self._base = base_url.rstrip("/")
        self._search_fallback = search_fallback_url and search_fallback_url.rstrip("/")
        self._reverse_fallback = reverse_fallback_url and reverse_fallback_url.rstrip("/")
        self._cache: TTLCache[list[GeoResult]] = TTLCache(5_000, CACHE_TTL_S)
        self._primary_down_until = 0.0

    async def _primary(self, path: str, params: dict[str, Any]) -> list[GeoResult]:
        """Photon con cortacircuitos: si falló hace poco, ni lo intenta."""
        if time.monotonic() < self._primary_down_until:
            raise GeocodingUnavailable(self._base)
        try:
            data = await self._get(f"{self._base}{path}", params)
        except GeocodingUnavailable:
            self._primary_down_until = time.monotonic() + PRIMARY_COOLDOWN_S
            raise
        return [r for f in data.get("features", []) if (r := _feature_to_result(f))]

    async def search(
        self, query: str, *, near: tuple[float, float] | None = None, limit: int = 6
    ) -> list[GeoResult]:
        q = " ".join(query.split())[:120]
        if len(q) < 2:
            return []
        key = f"s|{q.lower()}|{near and (round(near[0], 1), round(near[1], 1))}|{limit}"
        if (hit := self._cache.get(key)) is not None:
            return hit
        params: dict[str, Any] = {"q": q, "limit": limit, "lang": "en"}
        if near:
            params.update(lat=near[0], lon=near[1])
        try:
            results = await self._primary("/api/", params)
        except GeocodingUnavailable:
            if not self._search_fallback:
                return []
            return await self._search_open_meteo(q, limit)
        self._cache.set(key, results)
        return results

    async def reverse(self, lat: float, lon: float) -> GeoResult | None:
        key = f"r|{round(lat, 3)}|{round(lon, 3)}"
        if (hit := self._cache.get(key)) is not None:
            return hit[0] if hit else None
        try:
            results = await self._primary("/reverse", {"lat": lat, "lon": lon, "lang": "en"})
        except GeocodingUnavailable:
            return await self._reverse_nominatim(lat, lon) if self._reverse_fallback else None
        self._cache.set(key, results)
        return results[0] if results else None

    async def _search_open_meteo(self, q: str, limit: int) -> list[GeoResult]:
        try:
            data = await self._get(
                f"{self._search_fallback}/v1/search",
                {"name": q, "count": limit, "language": "es", "format": "json"},
            )
        except GeocodingUnavailable:
            return []
        return [r for item in data.get("results") or [] if (r := _open_meteo_to_result(item))]

    async def _reverse_nominatim(self, lat: float, lon: float) -> GeoResult | None:
        try:
            data = await self._get(
                f"{self._reverse_fallback}/reverse",
                {"lat": lat, "lon": lon, "format": "jsonv2", "zoom": 14, "accept-language": "es"},
            )
        except GeocodingUnavailable:
            return None
        return _nominatim_to_result(data)

    async def _get(self, url: str, params: dict[str, Any]) -> dict[str, Any]:
        try:
            resp = await self._client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            log.warning("geocoding failed", extra={"url": url, "error": str(exc)})
            raise GeocodingUnavailable(url) from exc
        return data if isinstance(data, dict) else {}

    async def aclose(self) -> None:
        await self._client.aclose()
