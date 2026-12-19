"""Cobertura mundial: exploración bajo demanda, geocodificación, intención y gustos de invitado."""

from __future__ import annotations

import copy
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
import pytest_asyncio

from app.api.container import Container, build_container
from app.db.pool import DbPool
from app.etl.demo import CENTER, demo_elements
from app.main import create_app
from app.services.embeddings import HashingEmbedder
from app.services.geocoding import GeocodingService
from tests.integration.conftest import ORIGIN, make_settings

pytestmark = pytest.mark.integration

KYOTO = (35.0116, 135.7681)


def kyoto_elements() -> list[dict[str, Any]]:
    """Los POIs de demostración trasladados a Kioto (ids nuevos para no chocar)."""
    out = []
    for el in copy.deepcopy(demo_elements()):
        el["id"] += 1_000_000
        if "lat" in el:
            el["lat"] += KYOTO[0] - CENTER[0]
            el["lon"] += KYOTO[1] - CENTER[1]
        else:
            el["center"]["lat"] += KYOTO[0] - CENTER[0]
            el["center"]["lon"] += KYOTO[1] - CENTER[1]
        out.append(el)
    return out


class FakeWorld:
    """Simula Overpass y Photon: cuenta cuántas veces se explora."""

    def __init__(self, *, overpass_down: bool = False) -> None:
        self.overpass_calls = 0
        self.overpass_down = overpass_down

    def handler(self, request: httpx.Request) -> httpx.Response:
        if "interpreter" in request.url.path:
            self.overpass_calls += 1
            if self.overpass_down:
                return httpx.Response(400, text="bad")
            return httpx.Response(200, json={"elements": kyoto_elements()})
        if request.url.path.startswith("/api") or request.url.path.startswith("/reverse"):
            return httpx.Response(
                200,
                json={
                    "features": [
                        {
                            "geometry": {"coordinates": [KYOTO[1], KYOTO[0]]},
                            "properties": {"name": "Kyoto", "country": "Japan", "type": "city"},
                        }
                    ]
                },
            )
        return httpx.Response(404)


def make_client_app(pool: DbPool, embedder: HashingEmbedder, world: FakeWorld) -> Container:
    http = httpx.AsyncClient(transport=httpx.MockTransport(world.handler))
    return build_container(
        make_settings(explore_rate_limit_per_minute=50),
        pool,
        embedder,
        http=http,
        geocoding=GeocodingService(http, "https://photon.test"),
    )


@pytest_asyncio.fixture
async def world() -> FakeWorld:
    return FakeWorld()


@pytest_asyncio.fixture
async def gclient(
    seeded: DbPool, embedder: HashingEmbedder, world: FakeWorld
) -> AsyncIterator[httpx.AsyncClient]:
    container = make_client_app(seeded, embedder, world)
    app = create_app(container.settings, container)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        yield c


async def test_explores_new_city_once(gclient: httpx.AsyncClient, world: FakeWorld) -> None:
    body = {"lat": KYOTO[0], "lon": KYOTO[1], "radius_m": 2000}
    before = (await gclient.post("/v1/recommendations", json={**body, "limit": 5})).json()
    assert before["results"] == []

    first = (await gclient.post("/v1/areas/ensure", json=body)).json()
    assert first["status"] == "explored" and first["places_added"] == 25
    assert world.overpass_calls == 1

    second = (await gclient.post("/v1/areas/ensure", json=body)).json()
    assert second["status"] == "covered" and world.overpass_calls == 1  # idempotente

    after = (await gclient.post("/v1/recommendations", json={**body, "limit": 5})).json()
    assert len(after["results"]) == 5
    assert after["meta"]["timezone"] == "Asia/Tokyo"


async def test_overpass_down_reports_unavailable(seeded: DbPool, embedder: HashingEmbedder) -> None:
    world = FakeWorld(overpass_down=True)
    container = make_client_app(seeded, embedder, world)
    result = await container.coverage.ensure(KYOTO[0], KYOTO[1], 1500)
    assert result.status == "unavailable"
    assert await container.coverage.needs_exploration(KYOTO[0], KYOTO[1], 1500)


async def test_geo_search_and_reverse(gclient: httpx.AsyncClient) -> None:
    [res] = (await gclient.get("/v1/geo/search", params={"q": "Kioto"})).json()
    assert res["name"] == "Kyoto" and res["radius_m"] == 5000
    rev = (await gclient.get("/v1/geo/reverse", params={"lat": KYOTO[0], "lon": KYOTO[1]})).json()
    assert rev["country"] == "Japan"
    assert (await gclient.get("/v1/geo/search", params={"q": "k"})).status_code == 422


async def test_intent_is_understood_and_boosts(gclient: httpx.AsyncClient) -> None:
    data = (
        await gclient.post(
            "/v1/recommendations",
            json={**ORIGIN, "query": "café para trabajar con wifi", "limit": 3},
        )
    ).json()
    assert {"cafetería", "wifi"} <= set(data["meta"]["understood"])
    top = data["results"][0]
    assert top["place"]["category"] == "cafe"
    assert any(t["tag"] == "amenity:wifi" for t in top["matched_tags"])


async def test_open_now_hint_in_query(gclient: httpx.AsyncClient) -> None:
    data = (
        await gclient.post("/v1/recommendations", json={**ORIGIN, "query": "tacos abiertos ahora"})
    ).json()
    assert data["meta"]["open_now_applied"] is True


async def test_guest_preferences_personalize(gclient: httpx.AsyncClient) -> None:
    prefs = {"categories": ["museum"], "interests": ["history"], "radius_m": 8000}
    data = (
        await gclient.post("/v1/recommendations", json={**ORIGIN, "limit": 3, "preferences": prefs})
    ).json()
    assert data["meta"]["personalized"] is True
    assert data["meta"]["radius_m"] == 8000
    assert data["results"][0]["place"]["category"] == "museum"
