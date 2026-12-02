"""Catálogo de opciones para el onboarding y los filtros del frontend."""

from __future__ import annotations

from fastapi import APIRouter

from app.domain.taxonomy import (
    AMBIENCE_LABELS_ES,
    AMENITY_LABELS_ES,
    CATEGORY_LABELS_ES,
    CUISINE_LABELS_ES,
    DIET_LABELS_ES,
    INTEREST_LABELS_ES,
    Budget,
)
from app.schemas.base import ApiModel

router = APIRouter(prefix="/v1/catalog", tags=["catalog"])


class Option(ApiModel):
    value: str
    label: str


class Catalog(ApiModel):
    categories: list[Option]
    cuisines: list[Option]
    interests: list[Option]
    dietary: list[Option]
    amenities: list[Option]
    ambience: list[Option]
    budgets: list[Option]


def _opts(labels: dict[str, str]) -> list[Option]:
    return [Option(value=str(k), label=v) for k, v in labels.items()]


_CATALOG = Catalog(
    categories=_opts({str(k): v for k, v in CATEGORY_LABELS_ES.items()}),
    cuisines=_opts(CUISINE_LABELS_ES),
    interests=_opts(INTEREST_LABELS_ES),
    dietary=_opts(DIET_LABELS_ES),
    amenities=_opts(AMENITY_LABELS_ES),
    ambience=_opts(AMBIENCE_LABELS_ES),
    budgets=_opts({Budget.LOW: "$", Budget.MEDIUM: "$$", Budget.HIGH: "$$$"}),
)


@router.get("", response_model=Catalog, summary="Opciones de preferencias y filtros")
async def catalog() -> Catalog:
    return _CATALOG
