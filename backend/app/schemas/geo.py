"""Esquemas de geocodificación y cobertura."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from app.schemas.base import ApiModel


class GeoPlace(ApiModel):
    name: str
    label: str
    lat: float
    lon: float
    kind: str
    country: str | None = None
    radius_m: int = Field(description="Radio sugerido al usarlo como destino")


class EnsureAreaRequest(ApiModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    radius_m: int = Field(3_000, ge=100, le=25_000)


class EnsureAreaResponse(ApiModel):
    status: Literal["covered", "explored", "unavailable"]
    tiles: int
    explored_tiles: int
    places_added: int
    seconds: float
