from __future__ import annotations

import pytest

from app.domain.intent import parse_intent


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "cafetería tranquila para trabajar con buen espresso",
            {"category:cafe", "amenity:wifi", "interest:work_friendly"},
        ),
        ("coffee shop to work", {"category:cafe", "amenity:wifi"}),
        ("tacos de madrugada", {"cuisine:tacos", "category:restaurant"}),
        (
            "comida vegana con terraza",
            {"diet:vegan", "amenity:outdoor_seating", "category:restaurant"},
        ),
        (
            "museo de historia para ir en familia",
            {"category:museum", "interest:history", "interest:family"},
        ),
        ("bares con mezcal", {"category:bar", "interest:nightlife"}),
        ("rooftop bar with a view at sunset", {"category:bar", "category:attraction"}),
        ("mercado de comida típica", {"category:market", "interest:local_food"}),
        ("obra de teatro", {"category:entertainment"}),
    ],
)
def test_detects_tags(text: str, expected: set[str]) -> None:
    assert expected <= parse_intent(text).tags


@pytest.mark.parametrize(
    ("text", "unexpected"),
    [
        ("algo barato", "category:bar"),
        ("estacionamiento parking", "category:park"),
        ("lugar público", "category:bar"),
        ("centro comercial", "category:restaurant"),
        ("descafeinado", "category:cafe"),
    ],
)
def test_avoids_false_positives(text: str, unexpected: str) -> None:
    assert unexpected not in parse_intent(text).tags


def test_budget_and_open_now() -> None:
    assert parse_intent("tacos baratos abiertos ahora").budget_level == 1
    assert parse_intent("cena elegante").budget_level == 3
    assert parse_intent("pizza open now").open_now
    assert not parse_intent("pizza").open_now


def test_empty_and_labels() -> None:
    assert parse_intent(None).tags == frozenset()
    assert "wifi" in parse_intent("café con wifi").labels
