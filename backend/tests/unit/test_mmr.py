from __future__ import annotations

import pytest

from app.domain.mmr import diversify, redundancy
from tests.factories import make_place, make_scored, offset

FAR = offset(2000)


def test_same_brand_is_fully_redundant() -> None:
    a = make_place(brand="Starbucks")
    b = make_place(brand="starbucks", lat=FAR[0], lon=FAR[1])
    assert redundancy(a, b, near_m=100) == 1.0


def test_nearby_and_same_subcategory_accumulate() -> None:
    a = make_place(subcategory="coffee_shop")
    b = make_place(subcategory="coffee_shop", lat=offset(50)[0])
    assert redundancy(a, b, near_m=100) == pytest.approx(0.6)


def test_same_subcategory_does_not_override_clear_relevance() -> None:
    """Pedir cafeterías y recibir cafeterías no es redundancia: sólo desempata."""
    best = make_scored(0.78, subcategory="coffee_shop")
    second_cafe = make_scored(0.63, subcategory="coffee_shop", lat=FAR[0])
    tacos = make_scored(0.60, subcategory="tacos", lat=offset(3000)[0])
    result = diversify([best, second_cafe, tacos], lam=0.8, window=3, near_m=100)
    assert [r.place.id for r in result] == [best.place.id, second_cafe.place.id, tacos.place.id]


def test_unrelated_places_have_no_redundancy() -> None:
    a = make_place(subcategory="coffee_shop")
    b = make_place(subcategory="history", lat=FAR[0], lon=FAR[1])
    assert redundancy(a, b, near_m=100) == 0.0


def test_chain_is_pushed_down() -> None:
    """5 sucursales de la misma cadena no deben acaparar el Top-3 (RN-03)."""
    chain = [make_scored(0.90 - i * 0.01, brand="Cadena", lat=offset(i * 500)[0]) for i in range(5)]
    museum = make_scored(0.75, category="museum", subcategory="history", lat=FAR[0])
    park = make_scored(0.72, category="park", lat=offset(4000)[0])
    result = diversify([*chain, museum, park], lam=0.8, window=3, near_m=100)
    top3_ids = {r.place.id for r in result[:3]}
    assert museum.place.id in top3_ids
    assert park.place.id in top3_ids
    assert len(result) == 7  # sólo reordena, no descarta


def test_lambda_one_keeps_relevance_order() -> None:
    items = [make_scored(s, brand="X") for s in (0.9, 0.8, 0.7)]
    result = diversify(items, lam=1.0, window=3, near_m=100)
    assert [r.score.total for r in result] == [0.9, 0.8, 0.7]


def test_limit() -> None:
    items = [make_scored(s, lat=offset(i * 1000)[0]) for i, s in enumerate((0.9, 0.8, 0.7))]
    assert len(diversify(items, lam=0.7, window=3, near_m=100, limit=2)) == 2


def test_empty() -> None:
    assert diversify([], lam=0.7, window=3, near_m=100) == []
