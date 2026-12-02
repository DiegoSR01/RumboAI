"""Modelos del dominio (inmutables, sin dependencias de IO ni de FastAPI)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID


@dataclass(frozen=True, slots=True)
class PlaceCandidate:
    """Lugar recuperado por la etapa de candidatos con sus señales crudas."""

    id: UUID
    name: str
    category: str
    lat: float
    lon: float
    distance_m: float
    similarity: float | None = None  # coseno contra el vector de intención (None: sin vector)
    subcategory: str | None = None
    brand: str | None = None
    description: str | None = None
    address: str | None = None
    tags: frozenset[str] = frozenset()
    metadata: dict[str, Any] = field(default_factory=dict)
    avg_rating: float = 0.0
    rating_count: int = 0


@dataclass(frozen=True, slots=True)
class UserContext:
    """Señales explícitas del usuario/consulta que alimentan S_afinidad."""

    wanted_tags: frozenset[str] = frozenset()
    budget_level: int | None = None  # 1..3
    dismissed_place_ids: frozenset[UUID] = frozenset()


@dataclass(frozen=True, slots=True)
class ScoreBreakdown:
    """Desglose de RN-01. Un componente ``None`` no participó (peso renormalizado)."""

    semantic: float | None
    proximity: float
    affinity: float | None
    quality: float
    penalty: float  # multiplicador final (1.0 = sin penalización)
    total: float


@dataclass(frozen=True, slots=True)
class ScoredPlace:
    place: PlaceCandidate
    score: ScoreBreakdown
    matched_tags: tuple[str, ...] = ()
