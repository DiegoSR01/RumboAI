"""Esquemas del motor de recomendación (RF-04, RF-06, RF-07)."""

from __future__ import annotations

import re
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from app.core.config import ScoringWeights
from app.domain.taxonomy import Budget, Category
from app.schemas.base import ApiModel
from app.schemas.places import PlaceSummary, TagOut
from app.schemas.profile import Preferences

_TAG_RE = re.compile(r"^[a-z_]+:[a-z0-9_]+$")

ExplanationSource = Literal["llm", "cache", "template"]


class Location(ApiModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class RecommendationRequest(Location):
    query: str | None = Field(
        None, max_length=500, description="Intención en lenguaje natural", examples=[
            "cafetería tranquila para trabajar con buen espresso"
        ]
    )  # fmt: skip
    radius_m: int | None = Field(None, ge=100, le=25_000, description="Por defecto 5 km (RN-02)")
    explore_city: bool = Field(False, description="Ignora el radio (modo ciudad completa)")
    categories: list[Category] | None = None
    required_tags: list[str] | None = Field(None, max_length=10, examples=[["amenity:wifi"]])
    open_now: bool = False
    budget: Budget | None = None
    limit: int = Field(10, ge=1, le=50)
    explain: bool = Field(False, description="Genera explicaciones IA para el Top-K (RF-06)")
    weights: ScoringWeights | None = Field(None, description="Sobrescribe pesos de RN-01")
    preferences: Preferences | None = Field(
        None, description="Gustos de un invitado (guardados en su navegador); se ignoran con sesión"
    )

    @field_validator("required_tags")
    @classmethod
    def _tags_format(cls, v: list[str] | None) -> list[str] | None:
        if v and not all(_TAG_RE.match(t) for t in v):
            raise ValueError("Las etiquetas deben tener el formato grupo:valor")
        return v

    @model_validator(mode="after")
    def _radius_vs_explore(self) -> RecommendationRequest:
        if self.explore_city and self.radius_m is not None:
            raise ValueError("radius_m y explore_city son excluyentes")
        return self


class ScoreOut(ApiModel):
    total: float
    semantic: float | None
    proximity: float
    affinity: float | None
    quality: float
    penalty: float


class ExplanationOut(ApiModel):
    text: str
    source: ExplanationSource
    model: str | None = None


class RecommendationItem(ApiModel):
    rank: int
    place: PlaceSummary
    distance_m: float
    open_now: bool | None
    score: ScoreOut
    matched_tags: list[TagOut]
    explanation: ExplanationOut | None = None


class RecommendationMeta(ApiModel):
    mode: Literal["radius", "city"]
    radius_m: int | None
    candidates: int
    personalized: bool
    query: str | None
    understood: list[str] = Field(
        default_factory=list, description="Lo que se entendió de la consulta"
    )
    open_now_applied: bool = False
    timezone: str
    weights: ScoringWeights
    timings_ms: dict[str, float]


class RecommendationResponse(ApiModel):
    results: list[RecommendationItem]
    meta: RecommendationMeta


class ExplanationRequest(Location):
    place_ids: list[UUID] = Field(min_length=1, max_length=10)
    query: str | None = Field(None, max_length=500)
    preferences: Preferences | None = None


class ExplanationItem(ApiModel):
    place_id: UUID
    explanation: ExplanationOut


class ExplanationResponse(ApiModel):
    items: list[ExplanationItem]
    timings_ms: dict[str, float]
