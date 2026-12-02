"""Esquemas de perfil, interacciones y colecciones."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from app.domain.taxonomy import (
    AMENITY_LABELS_ES,
    CUISINE_LABELS_ES,
    DIET_LABELS_ES,
    INTEREST_LABELS_ES,
    Budget,
    Category,
)
from app.schemas.base import ApiModel
from app.schemas.places import PlaceSummary


def _restrict(values: list[str], allowed: dict[str, str], field: str) -> list[str]:
    bad = sorted(set(values) - allowed.keys())
    if bad:
        raise ValueError(f"Valores no válidos en {field}: {bad}")
    return sorted(set(values))


class Preferences(ApiModel):
    """Gustos explícitos del onboarding (RF-02)."""

    categories: list[Category] = Field(default_factory=list)
    cuisines: list[str] = Field(default_factory=list, max_length=15)
    interests: list[str] = Field(default_factory=list, max_length=10)
    dietary: list[str] = Field(default_factory=list, max_length=5)
    amenities: list[str] = Field(default_factory=list, max_length=7)
    ambience: Literal["quiet", "social", "any"] = "any"
    budget: Budget | None = None
    radius_m: int = Field(5_000, ge=500, le=25_000)
    about: str | None = Field(None, max_length=300, description="Descripción libre de gustos")

    @field_validator("cuisines")
    @classmethod
    def _cuisines(cls, v: list[str]) -> list[str]:
        return _restrict(v, CUISINE_LABELS_ES, "cuisines")

    @field_validator("interests")
    @classmethod
    def _interests(cls, v: list[str]) -> list[str]:
        return _restrict(v, INTEREST_LABELS_ES, "interests")

    @field_validator("dietary")
    @classmethod
    def _dietary(cls, v: list[str]) -> list[str]:
        return _restrict(v, DIET_LABELS_ES, "dietary")

    @field_validator("amenities")
    @classmethod
    def _amenities(cls, v: list[str]) -> list[str]:
        return _restrict(v, AMENITY_LABELS_ES, "amenities")


class ProfileOut(ApiModel):
    user_id: UUID
    preferences: Preferences
    onboarded: bool
    learned_from_interactions: bool


InteractionType = Literal["view", "save", "visit", "dismiss", "review"]


class InteractionIn(ApiModel):
    place_id: UUID
    type: InteractionType
    rating: int | None = Field(None, ge=1, le=5)
    review_text: str | None = Field(None, max_length=1000)

    @model_validator(mode="after")
    def _review_rules(self) -> InteractionIn:
        if self.type == "review" and not (self.rating or self.review_text):
            raise ValueError("Una reseña requiere calificación o texto")
        if self.type != "review" and self.review_text:
            raise ValueError("Sólo las reseñas pueden llevar texto")
        return self


class InteractionOut(ApiModel):
    id: UUID
    place_id: UUID
    type: InteractionType
    rating: int | None
    review_text: str | None
    created_at: datetime
    profile_updated: bool = False


class CollectionIn(ApiModel):
    name: str = Field(min_length=1, max_length=80)

    @field_validator("name")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("El nombre no puede estar vacío")
        return v


class CollectionOut(ApiModel):
    id: UUID
    name: str
    created_at: datetime
    places: list[PlaceSummary]


class CollectionItemIn(ApiModel):
    place_id: UUID
