"""Esquemas públicos de lugares (contrato API ↔ frontend)."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import Field

from app.domain.models import PlaceCandidate
from app.domain.taxonomy import tag_label_es
from app.schemas.base import ApiModel


class TagOut(ApiModel):
    tag: str
    label: str

    @classmethod
    def of(cls, value: str) -> TagOut:
        return cls(tag=value, label=tag_label_es(value))


class PlaceSummary(ApiModel):
    id: UUID
    name: str
    category: str
    subcategory: str | None = None
    lat: float
    lon: float
    address: str | None = None
    description: str | None = None
    tags: list[TagOut] = Field(default_factory=list)
    opening_hours: str | None = None
    image: str | None = None
    website: str | None = None
    phone: str | None = None
    avg_rating: float = 0.0
    rating_count: int = 0

    @classmethod
    def from_candidate(cls, p: PlaceCandidate) -> PlaceSummary:
        return cls.from_fields(
            id=p.id, name=p.name, category=p.category, subcategory=p.subcategory, lat=p.lat,
            lon=p.lon, address=p.address, description=p.description, tags=p.tags,
            metadata=p.metadata, avg_rating=p.avg_rating, rating_count=p.rating_count,
        )  # fmt: skip

    @classmethod
    def from_fields(cls, *, tags: Any, metadata: dict[str, Any], **fields: Any) -> PlaceSummary:
        return cls(
            **fields,
            tags=[TagOut.of(t) for t in sorted(tags) if not t.startswith("category:")],
            opening_hours=metadata.get("opening_hours"),
            image=metadata.get("image"),
            website=metadata.get("website"),
            phone=metadata.get("phone"),
        )


class ReviewOut(ApiModel):
    rating: int | None
    text: str
    created_at: datetime


class PlaceDetail(PlaceSummary):
    open_now: bool | None = None
    reviews: list[ReviewOut] = Field(default_factory=list)
    updated_at: datetime | None = None
