from __future__ import annotations

from collections.abc import AsyncIterator

import httpx
import pytest
import pytest_asyncio

from app.api.container import build_container
from app.db.pool import DbPool
from app.main import create_app
from app.services.embeddings import HashingEmbedder
from tests.fakes import FakeLLM, RecordingTelemetry
from tests.integration.conftest import ORIGIN, make_settings

pytestmark = pytest.mark.integration


@pytest_asyncio.fixture
async def llm() -> FakeLLM:
    return FakeLLM()


@pytest_asyncio.fixture
async def ai_client(
    seeded: DbPool, embedder: HashingEmbedder, llm: FakeLLM
) -> AsyncIterator[httpx.AsyncClient]:
    settings = make_settings(ai_rate_limit_per_minute=3)
    container = build_container(settings, seeded, embedder, llm=llm, telemetry=RecordingTelemetry())
    app = create_app(settings, container)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        yield c


async def test_inline_explanations_for_top_k(ai_client: httpx.AsyncClient, llm: FakeLLM) -> None:
    body = {**ORIGIN, "query": "café para trabajar", "limit": 8, "explain": True}
    data = (await ai_client.post("/v1/recommendations", json=body)).json()
    explained = [r for r in data["results"] if r["explanation"]]
    assert len(explained) == 5  # explain_top_k
    assert all(r["explanation"]["source"] == "llm" for r in explained)
    assert "explanations" in data["meta"]["timings_ms"]
    assert len(llm.calls) == 1


async def test_on_demand_endpoint_uses_db_cache(
    ai_client: httpx.AsyncClient, llm: FakeLLM, seeded: DbPool
) -> None:
    results = (await ai_client.post("/v1/recommendations", json={**ORIGIN, "limit": 2})).json()
    ids = [r["place"]["id"] for r in results["results"]]
    body = {**ORIGIN, "place_ids": ids, "query": "algo tranquilo"}

    first = (await ai_client.post("/v1/recommendations/explanations", json=body)).json()
    assert [i["place_id"] for i in first["items"]] == ids
    assert {i["explanation"]["source"] for i in first["items"]} == {"llm"}

    async with seeded.connection() as conn:
        row = await (await conn.execute("SELECT count(*) AS n FROM explanation_cache")).fetchone()
    assert row is not None and row["n"] == 2

    second = (await ai_client.post("/v1/recommendations/explanations", json=body)).json()
    assert {i["explanation"]["source"] for i in second["items"]} == {"cache"}
    assert len(llm.calls) == 1


async def test_ai_rate_limit(ai_client: httpx.AsyncClient) -> None:
    results = (await ai_client.post("/v1/recommendations", json={**ORIGIN, "limit": 1})).json()
    body = {**ORIGIN, "place_ids": [results["results"][0]["place"]["id"]]}
    codes = [
        (await ai_client.post("/v1/recommendations/explanations", json=body)).status_code
        for _ in range(4)
    ]
    assert codes == [200, 200, 200, 429]
    resp = await ai_client.post("/v1/recommendations/explanations", json=body)
    assert resp.json()["error"]["code"] == "rate_limited" and "Retry-After" in resp.headers

    # La búsqueda sin IA no consume cuota de IA.
    assert (await ai_client.post("/v1/recommendations", json=ORIGIN)).status_code == 200


async def test_templates_when_llm_disabled(client: httpx.AsyncClient) -> None:
    data = (
        await client.post("/v1/recommendations", json={**ORIGIN, "limit": 3, "explain": True})
    ).json()
    assert {r["explanation"]["source"] for r in data["results"]} == {"template"}
