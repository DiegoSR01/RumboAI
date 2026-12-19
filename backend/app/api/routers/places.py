"""Ficha de detalle de un lugar."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter

from app.api.deps import ContainerDep
from app.core.errors import NotFoundError
from app.domain.opening_hours import is_open
from app.schemas.places import PlaceDetail, PlaceSummary, ReviewOut
from app.services.timezones import tz_for

router = APIRouter(prefix="/v1/places", tags=["places"])


@router.get("/{place_id}", response_model=PlaceDetail, summary="Detalle de un lugar")
async def get_place(place_id: UUID, container: ContainerDep) -> PlaceDetail:
    row = await container.places.get(place_id)
    if row is None:
        raise NotFoundError("Lugar no encontrado")
    reviews = await container.interactions.recent_reviews(place_id)
    summary = PlaceSummary.from_fields(
        id=row["id"], name=row["name"], category=row["category"],
        subcategory=row["subcategory"], lat=row["lat"], lon=row["lon"], address=row["address"],
        description=row["description"], tags=row["tags"], metadata=row["metadata"],
        avg_rating=row["avg_rating"], rating_count=row["rating_count"],
    )  # fmt: skip
    now = datetime.now(tz_for(row["lat"], row["lon"], container.settings.default_timezone))
    return PlaceDetail(
        **summary.model_dump(),
        open_now=is_open(summary.opening_hours, now),
        reviews=[
            ReviewOut(rating=r.rating, text=r.review_text, created_at=r.created_at) for r in reviews
        ],
        updated_at=row["updated_at"],
    )
