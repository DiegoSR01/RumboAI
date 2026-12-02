from __future__ import annotations

import httpx
import numpy as np
import pytest

from app.domain.vectors import cosine
from app.etl.demo import demo_elements
from app.etl.describe import build_document, content_hash, synthetic_summary
from app.etl.normalize import classify, encode_osm_id, normalize_element, normalize_elements
from app.etl.sources.overpass import BBox, build_query
from app.etl.sources.wikidata import fetch_descriptions
from app.etl.zones import load_zones
from app.services.embeddings import HashingEmbedder


class TestNormalize:
    def test_restaurant_full(self) -> None:
        rec = normalize_element(
            {
                "type": "node",
                "id": 42,
                "lat": 19.29,
                "lon": -99.65,
                "tags": {
                    "name": "Verde Raíz",
                    "amenity": "restaurant",
                    "cuisine": "Vegan; Mexican",
                    "diet:vegan": "only",
                    "internet_access": "wlan",
                    "addr:street": "Av. Hidalgo",
                    "addr:housenumber": "100",
                    "addr:city": "Toluca",
                    "contact:website": "https://example.com",
                    "opening_hours": "Mo-Fr 09:00-18:00",
                },
            }
        )
        assert rec is not None
        assert rec.osm_id == 421
        assert rec.category == "restaurant"
        assert rec.subcategory == "vegan"
        assert rec.address == "Av. Hidalgo 100, Toluca"
        assert {"cuisine:vegan", "cuisine:mexican", "diet:vegan", "amenity:wifi"} <= set(rec.tags)
        assert "interest:local_food" in rec.tags
        assert rec.metadata["website"] == "https://example.com"
        assert rec.metadata["wifi"] is True

    def test_way_uses_center(self) -> None:
        rec = normalize_element(
            {"type": "way", "id": 7, "center": {"lat": 1.0, "lon": 2.0},
             "tags": {"name": "Parque", "leisure": "park"}}
        )  # fmt: skip
        assert rec is not None and (rec.lat, rec.lon, rec.osm_id) == (1.0, 2.0, 72)
        assert "interest:nature" in rec.tags

    @pytest.mark.parametrize(
        "element",
        [
            {
                "type": "node",
                "id": 1,
                "lat": 0,
                "lon": 0,
                "tags": {"amenity": "cafe"},
            },  # sin nombre
            {"type": "node", "id": 1, "lat": 0, "lon": 0, "tags": {"name": "X", "shop": "bakery"}},
            {"type": "way", "id": 1, "tags": {"name": "X", "amenity": "cafe"}},  # sin coords
        ],
    )
    def test_rejected(self, element: dict) -> None:
        assert normalize_element(element) is None

    def test_osm_id_encoding_avoids_collisions(self) -> None:
        assert len({encode_osm_id(t, 5) for t in ("node", "way", "relation")}) == 3

    def test_classify_museum(self) -> None:
        assert classify({"tourism": "museum"}) == "museum"

    def test_demo_dataset_is_valid(self) -> None:
        records = normalize_elements(demo_elements())
        assert len(records) == len(demo_elements())
        assert {r.category for r in records} >= {"cafe", "restaurant", "museum", "park", "bar"}


class TestDescribe:
    def test_summary_only_uses_present_facts(self) -> None:
        text = synthetic_summary(
            name="Café X", category="cafe", tags=["category:cafe", "amenity:wifi"], metadata={}
        )
        assert "Café X es un(a) cafetería." in text
        assert "wifi" in text
        assert "Horario" not in text and "Cocina" not in text

    def test_document_includes_reviews_and_description(self) -> None:
        doc = build_document(
            name="M", category="museum", tags=[], metadata={}, description="Museo de arte.",
            reviews=["Excelente colección", "  "],
        )  # fmt: skip
        assert "Museo de arte." in doc and "Excelente colección" in doc

    def test_hash_is_stable(self) -> None:
        assert content_hash("abc") == content_hash("abc") != content_hash("abd")


class TestOverpass:
    def test_query_contains_bbox_and_selectors(self) -> None:
        q = build_query(BBox(1, 2, 3, 4))
        assert "(1,2,3,4)" in q and "out center tags;" in q and "museum" in q

    def test_zones_load(self) -> None:
        zones = load_zones()
        assert "toluca_centro" in zones
        z = zones["toluca_centro"].bbox
        assert z.south < z.north and z.west < z.east


class TestWikidata:
    async def test_prefers_spanish_wikipedia_and_falls_back_to_description(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            if "wikidata.org" in request.url.host:
                return httpx.Response(
                    200,
                    json={
                        "entities": {
                            "Q1": {
                                "sitelinks": {"eswiki": {"title": "Museo Uno"}},
                                "descriptions": {},
                            },
                            "Q2": {"sitelinks": {}, "descriptions": {"es": {"value": "monumento"}}},
                            "Q3": {"missing": ""},
                        }
                    },
                )
            assert request.url.host == "es.wikipedia.org"
            return httpx.Response(200, json={"extract": "Museo fundado en 1900."})

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            out = await fetch_descriptions(client, ["Q1", "Q2", "Q3", "bad"])
        assert out == {"Q1": "Museo fundado en 1900.", "Q2": "monumento"}

    async def test_api_failure_does_not_raise(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr("app.etl.sources.http.asyncio.sleep", _no_sleep)
        transport = httpx.MockTransport(lambda r: httpx.Response(503))
        async with httpx.AsyncClient(transport=transport) as client:
            assert await fetch_descriptions(client, ["Q1"]) == {}


async def _no_sleep(_: float) -> None:
    return None


class TestHashingEmbedder:
    def test_shape_and_norm(self) -> None:
        v = HashingEmbedder(384).embed_query("cafetería tranquila")
        assert v.shape == (384,) and np.linalg.norm(v) == pytest.approx(1.0)

    def test_lexical_similarity(self) -> None:
        e = HashingEmbedder(384)
        q = e.embed_query("cafetería tranquila para trabajar con espresso")
        cafe, tacos = e.embed_documents(
            [
                "Cafetería silenciosa con espresso, ideal para trabajar",
                "Tacos al pastor de madrugada",
            ]
        )
        assert cosine(q, cafe) > cosine(q, tacos)

    def test_accent_insensitive_and_deterministic(self) -> None:
        e = HashingEmbedder(64)
        assert np.allclose(e.embed_query("Café"), e.embed_query("cafe"))


def test_osm_description_is_kept_and_merged_with_wikipedia() -> None:
    rec = normalize_element(
        {"type": "node", "id": 1, "lat": 0, "lon": 0,
         "tags": {"name": "M", "tourism": "museum", "description": "Museo local."}}
    )  # fmt: skip
    assert rec is not None and rec.description == "Museo local."
    assert "description" not in rec.metadata
    merged = rec.with_description("Fundado en 1900.")
    assert merged.description == "Museo local.\nFundado en 1900."
    assert merged.with_description(None) is merged
