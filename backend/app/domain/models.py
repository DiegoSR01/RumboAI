"""Modelos del dominio (inmutables, sin dependencias de IO ni de FastAPI)."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any
from uuid import UUID


@dataclass(frozen=True, slots=True)
class PlaceRecord:
    """Lugar normalizado listo para persistir (salida del ETL)."""

    osm_id: int
    name: str
    category: str
    lat: float
    lon: float
    subcategory: str | None = None
    brand: str | None = None
    address: str | None = None
    description: str | None = None
    tags: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def wikidata(self) -> str | None:
        value = self.metadata.get("wikidata")
        return str(value) if value else None

    def enriched(self, extra: Any) -> PlaceRecord:
        """Aplica un enriquecimiento externo (``description`` e ``image``) si existe."""
        if extra is None:
            return self
        rec = self.with_description(getattr(extra, "description", None))
        image = getattr(extra, "image", None)
        return replace(rec, metadata={**rec.metadata, "image": image}) if image else rec

    def with_description(self, description: str | None) -> PlaceRecord:
        """Añade texto enciclopédico conservando la descripción propia de OSM si existe."""
        if not description or description == self.description:
            return self
        merged = f"{self.description}\n{description}" if self.description else description
        return replace(self, description=merged)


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
