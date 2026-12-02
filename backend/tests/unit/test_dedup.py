from __future__ import annotations

from dataclasses import dataclass

import pytest

from app.domain.dedup import deduplicate, is_duplicate, name_similarity, normalize_name
from tests.factories import offset


@dataclass(frozen=True)
class Rec:
    name: str
    lat: float
    lon: float
    osm_id: int | None = None


def rec(name: str, meters: float = 0, osm_id: int | None = None) -> Rec:
    lat, lon = offset(meters)
    return Rec(name, lat, lon, osm_id)


def test_normalize_name() -> None:
    assert normalize_name("Café   La Gloria!!") == "gloria"
    assert normalize_name("Museo de Bellas Artes") == "museo bellas artes"


def test_same_osm_id_is_duplicate_even_far() -> None:
    assert is_duplicate(rec("A", 0, 1), rec("Z", 5000, 1))


@pytest.mark.parametrize(
    ("a", "b"),
    [("Starbucks Coffee", "Starbucks Cofee"), ("Café La Gloria", "La Gloria Café")],
)
def test_similar_names_close_are_duplicates(a: str, b: str) -> None:
    assert name_similarity(a, b) > 0.85
    assert is_duplicate(rec(a, 0), rec(b, 15))


def test_similar_names_far_are_not_duplicates() -> None:
    assert not is_duplicate(rec("Starbucks", 0), rec("Starbucks", 40))


def test_different_names_close_are_not_duplicates() -> None:
    assert not is_duplicate(rec("Museo de Bellas Artes", 0), rec("Taquería El Güero", 5))


def test_batch_dedup_keeps_first_and_uses_prefer() -> None:
    records = [rec("La Gloria", 0, 1), rec("La Gloria Café", 10), rec("Otro lugar", 500)]
    assert [r.name for r in deduplicate(records)] == ["La Gloria", "Otro lugar"]

    longest = deduplicate(records, prefer=lambda a, b: max(a, b, key=lambda r: len(r.name)))
    assert longest[0].name == "La Gloria Café"


def test_batch_dedup_across_grid_cells() -> None:
    # 25 m de separación cae en celdas distintas de la rejilla; aun así deben fusionarse.
    records = [rec("Sanborns", 0), rec("Sanborns", 25)]
    assert len(deduplicate(records)) == 1
