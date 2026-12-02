"""Fábricas de objetos de prueba compartidas (DRY entre tests unitarios e integración)."""

from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from app.core.config import ScoringWeights
from app.domain.models import PlaceCandidate, ScoreBreakdown, ScoredPlace
from app.domain.scoring import ScoringParams

# Toluca centro (Catedral) — referencia para coordenadas de prueba.
ORIGIN = (19.2925, -99.6569)
METERS_PER_DEG_LAT = 111_320


def offset(
    meters_north: float, lat: float = ORIGIN[0], lon: float = ORIGIN[1]
) -> tuple[float, float]:
    return lat + meters_north / METERS_PER_DEG_LAT, lon


def make_place(**overrides: Any) -> PlaceCandidate:
    defaults: dict[str, Any] = {
        "id": uuid4(),
        "name": "Lugar de prueba",
        "category": "cafe",
        "lat": ORIGIN[0],
        "lon": ORIGIN[1],
        "distance_m": 500.0,
        "similarity": 0.8,
        "tags": frozenset({"category:cafe"}),
    }
    defaults.update(overrides)
    if isinstance(defaults["tags"], set | list | tuple):
        defaults["tags"] = frozenset(defaults["tags"])
    return PlaceCandidate(**defaults)


def make_scored(total: float, place_id: UUID | None = None, **place_overrides: Any) -> ScoredPlace:
    place = make_place(id=place_id or uuid4(), **place_overrides)
    return ScoredPlace(
        place=place,
        score=ScoreBreakdown(
            semantic=None, proximity=1.0, affinity=None, quality=0.5, penalty=1.0, total=total
        ),
    )


def default_params(**overrides: Any) -> ScoringParams:
    base: dict[str, Any] = {
        "weights": ScoringWeights(),
        "proximity_half_life_m": 1500.0,
        "dismiss_penalty": 0.3,
    }
    base.update(overrides)
    return ScoringParams(**base)
