"""Tiles, geocodificación y zona horaria (cobertura mundial)."""

from __future__ import annotations

import httpx
import pytest

from app.domain.tiles import (
    TILE_DEG,
    tile_bbox,
    tile_of,
    tiles_for_radius,
    tiles_inside,
    union_bbox,
)
from app.services.geocoding import GeocodingService
from app.services.timezones import tz_for


class TestTiles:
    def test_tile_roundtrip(self) -> None:
        key = tile_of(35.0116, 135.7681)  # Kioto
        s, w, n, e = tile_bbox(key)
        assert s <= 35.0116 < n and w <= 135.7681 < e
        assert n - s == pytest.approx(TILE_DEG)

    def test_negative_coordinates(self) -> None:
        key = tile_of(-34.6037, -58.3816)  # Buenos Aires
        s, w, n, e = tile_bbox(key)
        assert s <= -34.6037 < n and w <= -58.3816 < e

    def test_radius_covers_point_and_grows(self) -> None:
        small = tiles_for_radius(19.4326, -99.1332, 500)
        big = tiles_for_radius(19.4326, -99.1332, 5000)
        assert tile_of(19.4326, -99.1332) in small
        assert set(small) <= set(big) and len(big) > len(small)

    def test_tiles_inside_bbox_are_fully_contained(self) -> None:
        keys = tiles_inside(19.26, -99.70, 19.32, -99.62)
        assert keys
        for k in keys:
            s, w, n, e = tile_bbox(k)
            assert (
                s >= 19.26 - 1e-9
                and n <= 19.32 + 1e-9
                and w >= -99.70 - 1e-9
                and e <= -99.62 + 1e-9
            )

    def test_union_bbox(self) -> None:
        a, b = "0:0", "1:2"
        assert union_bbox([a, b]) == pytest.approx((0, 0, 2 * TILE_DEG, 3 * TILE_DEG))
        with pytest.raises(ValueError):
            union_bbox([])


PHOTON = {
    "features": [
        {
            "geometry": {"coordinates": [135.7681, 35.0116]},
            "properties": {
                "name": "Kyoto",
                "state": "Kyoto Prefecture",
                "country": "Japan",
                "type": "city",
            },
        },
        {"geometry": {"coordinates": []}, "properties": {"name": "roto"}},
    ]
}


OPEN_METEO = {
    "name": "Kioto",
    "latitude": 35.02107,
    "longitude": 135.75385,
    "feature_code": "PPLA",
    "country": "Japón",
    "admin1": "Prefectura de Kioto",
    "admin2": "Kioto",
}

NOMINATIM = {
    "lat": "19.4190",
    "lon": "-99.1620",
    "addresstype": "suburb",
    "address": {"suburb": "Roma Norte", "city": "Ciudad de México", "country": "México"},
}


class TestGeocoding:
    async def test_search_parses_and_caches(self) -> None:
        calls = []

        def handler(req: httpx.Request) -> httpx.Response:
            calls.append(req.url)
            return httpx.Response(200, json=PHOTON)

        svc = GeocodingService(
            httpx.AsyncClient(transport=httpx.MockTransport(handler)), "https://p.test"
        )
        [res] = await svc.search("Kioto")
        assert (res.name, res.label, res.kind, res.radius_m) == (
            "Kyoto",
            "Kyoto, Kyoto Prefecture, Japan",
            "city",
            5000,
        )
        assert (res.lat, res.lon) == (35.0116, 135.7681)
        await svc.search("kioto")
        assert len(calls) == 1  # caché por texto normalizado
        assert await svc.search("k") == []

    async def test_failures_return_empty_without_caching(self) -> None:
        responses = [httpx.Response(503), httpx.Response(200, json=PHOTON)]
        svc = GeocodingService(
            httpx.AsyncClient(transport=httpx.MockTransport(lambda r: responses.pop(0))),
            "https://p.test",
            search_fallback_url=None,
        )
        assert await svc.search("Kioto") == []
        svc._primary_down_until = 0.0  # pasa el enfriamiento
        assert len(await svc.search("Kioto")) == 1

    async def test_primary_is_skipped_while_cooling_down(self) -> None:
        hosts: list[str] = []

        def handler(req: httpx.Request) -> httpx.Response:
            hosts.append(req.url.host)
            if req.url.host == "p.test":
                return httpx.Response(503)
            return httpx.Response(200, json={"results": [OPEN_METEO]})

        svc = GeocodingService(
            httpx.AsyncClient(transport=httpx.MockTransport(handler)),
            "https://p.test",
            search_fallback_url="https://om.test",
        )
        await svc.search("Kioto")
        await svc.search("Kyoto")
        assert hosts == ["p.test", "om.test", "om.test"]

    async def test_search_falls_back_to_open_meteo_without_caching(self) -> None:
        photon_up = False

        def handler(req: httpx.Request) -> httpx.Response:
            if req.url.host == "p.test":
                return httpx.Response(200, json=PHOTON) if photon_up else httpx.Response(503)
            assert req.url.params["language"] == "es"
            return httpx.Response(200, json={"results": [OPEN_METEO]})

        svc = GeocodingService(
            httpx.AsyncClient(transport=httpx.MockTransport(handler)),
            "https://p.test",
            search_fallback_url="https://om.test",
        )
        [res] = await svc.search("Kioto")
        assert (res.name, res.label, res.kind, res.radius_m) == (
            "Kioto",
            "Kioto, Prefectura de Kioto, Japón",
            "city",
            5000,
        )
        photon_up = True  # el principal se recupera: la respuesta de respaldo no quedó en caché
        svc._primary_down_until = 0.0
        [res] = await svc.search("Kioto")
        assert res.label == "Kyoto, Kyoto Prefecture, Japan"

    async def test_reverse_falls_back_to_nominatim(self) -> None:
        def handler(req: httpx.Request) -> httpx.Response:
            if req.url.host == "p.test":
                raise httpx.ConnectError("All connection attempts failed")
            return httpx.Response(200, json=NOMINATIM)

        svc = GeocodingService(
            httpx.AsyncClient(transport=httpx.MockTransport(handler)),
            "https://p.test",
            reverse_fallback_url="https://nom.test",
        )
        res = await svc.reverse(19.419, -99.162)
        assert res is not None
        assert (res.name, res.label, res.kind) == (
            "Roma Norte",
            "Roma Norte, Ciudad de México, México",
            "district",
        )

    async def test_reverse(self) -> None:
        svc = GeocodingService(
            httpx.AsyncClient(
                transport=httpx.MockTransport(lambda r: httpx.Response(200, json=PHOTON))
            ),
            "https://p.test",
        )
        res = await svc.reverse(35.01, 135.76)
        assert res is not None and res.country == "Japan"


@pytest.mark.parametrize(
    ("lat", "lon", "tz"),
    [
        (35.0116, 135.7681, "Asia/Tokyo"),
        (19.29, -99.65, "America/Mexico_City"),
        (41.39, 2.17, "Europe/Madrid"),
    ],
)
def test_timezone_for_coordinates(lat: float, lon: float, tz: str) -> None:
    assert str(tz_for(lat, lon, "UTC")) == tz


def test_timezone_falls_back_in_the_ocean() -> None:
    assert str(tz_for(0.0, -140.0, "America/Mexico_City")) in {"America/Mexico_City", "Etc/GMT+9"}
