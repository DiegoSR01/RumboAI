from __future__ import annotations

from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import httpx
import pytest

from app.api.container import Container
from app.schemas.recommendations import RecommendationRequest
from tests.integration.conftest import ORIGIN

pytestmark = pytest.mark.integration


async def recommend(client: httpx.AsyncClient, **body: Any) -> dict[str, Any]:
    resp = await client.post("/v1/recommendations", json={**ORIGIN, **body})
    assert resp.status_code == 200, resp.text
    return resp.json()


async def test_guest_search_contract(client: httpx.AsyncClient) -> None:
    data = await recommend(client, limit=5)
    assert len(data["results"]) == 5
    assert data["meta"]["mode"] == "radius" and data["meta"]["radius_m"] == 5000
    assert data["meta"]["personalized"] is False
    first = data["results"][0]
    assert {"place", "distance_m", "score", "matched_tags", "open_now", "rank"} <= first.keys()
    assert 0 <= first["score"]["total"] <= 1
    assert first["score"]["semantic"] is None  # sin consulta ni perfil


async def test_semantic_query_ranks_relevant_first(client: httpx.AsyncClient) -> None:
    data = await recommend(client, query="museo de historia regional matlatzinca", limit=3)
    assert data["results"][0]["place"]["name"] == "Museo de Historia Regional"


async def test_radius_is_hard_filter(client: httpx.AsyncClient) -> None:
    data = await recommend(client, radius_m=1000, limit=50)
    assert all(r["distance_m"] <= 1000 for r in data["results"])


async def test_explore_city_ignores_radius(client: httpx.AsyncClient) -> None:
    near = await recommend(client, radius_m=500, limit=50)
    city = await recommend(client, explore_city=True, query="café", limit=50)
    assert city["meta"]["mode"] == "city"
    assert len(city["results"]) > len(near["results"])


async def test_category_and_required_tags_filters(client: httpx.AsyncClient) -> None:
    data = await recommend(client, categories=["cafe"], required_tags=["amenity:wifi"], limit=20)
    assert data["results"]
    for r in data["results"]:
        assert r["place"]["category"] == "cafe"
        assert "amenity:wifi" in {t["tag"] for t in r["place"]["tags"]}


async def test_mmr_keeps_chain_out_of_top3(client: httpx.AsyncClient) -> None:
    data = await recommend(client, query="Café Portales cafetería", limit=5)
    top3 = [r["place"]["name"] for r in data["results"][:3]]
    assert sum(name.startswith("Café Portales") for name in top3) <= 1


async def test_validation_errors(client: httpx.AsyncClient) -> None:
    resp = await client.post(
        "/v1/recommendations", json={**ORIGIN, "radius_m": 1000, "explore_city": True}
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "validation_error"
    resp = await client.post("/v1/recommendations", json={**ORIGIN, "radius_m": 99_000})
    assert resp.status_code == 422


async def test_engine_latency_budget(client: httpx.AsyncClient) -> None:
    """RNF-01: el motor (sin LLM) debe responder en < 400 ms."""
    data = await recommend(client, query="tacos de madrugada", limit=10)
    assert data["meta"]["timings_ms"]["total"] < 400


async def test_open_now_excludes_known_closed(container: Container) -> None:
    sunday_10am = datetime(2026, 12, 13, 10, 0, tzinfo=ZoneInfo("America/Mexico_City"))
    req = RecommendationRequest(**ORIGIN, open_now=True, limit=50, radius_m=10_000)
    resp = await container.recommender.recommend(req, None, now=sunday_10am)
    names = {r.place.name for r in resp.results}
    assert "La Taza Silenciosa" not in names  # Mo-Fr / Sa 09-14
    assert "Café Nevado" in names  # Mo-Su 08-21
    assert all(r.open_now is not False for r in resp.results)


async def test_catalog_and_health(client: httpx.AsyncClient) -> None:
    catalog = (await client.get("/v1/catalog")).json()
    assert {"value": "cafe", "label": "cafetería"} in catalog["categories"]
    ready = (await client.get("/health/ready")).json()
    assert ready["status"] == "ok" and ready["places"] == 25


async def test_place_detail_and_404(client: httpx.AsyncClient) -> None:
    data = await recommend(client, limit=1)
    pid = data["results"][0]["place"]["id"]
    detail = (await client.get(f"/v1/places/{pid}")).json()
    assert detail["id"] == pid and "reviews" in detail
    resp = await client.get("/v1/places/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 404 and resp.json()["error"]["code"] == "not_found"
