"""Destinos en cualquier parte del mundo: búsqueda de lugares y exploración bajo demanda."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.api.deps import ContainerDep, client_ip
from app.core.errors import NotFoundError, RateLimitedError
from app.core.rate_limit import SlidingWindowLimiter
from app.schemas.geo import EnsureAreaRequest, EnsureAreaResponse, GeoPlace

router = APIRouter(tags=["geo"])


def _limit(limiter: SlidingWindowLimiter, request: Request) -> None:
    wait = limiter.check(client_ip(request))
    if wait:
        raise RateLimitedError(f"Demasiadas solicitudes. Intenta en {wait} s.", retry_after_s=wait)


@router.get("/v1/geo/search", response_model=list[GeoPlace], summary="Autocompletar destinos")
async def search(
    request: Request,
    container: ContainerDep,
    q: Annotated[str, Query(min_length=2, max_length=120)],
    lat: Annotated[float | None, Query(ge=-90, le=90)] = None,
    lon: Annotated[float | None, Query(ge=-180, le=180)] = None,
) -> list[GeoPlace]:
    _limit(container.geo_limiter, request)
    near = (lat, lon) if lat is not None and lon is not None else None
    results = await container.geocoding.search(q, near=near)
    return [GeoPlace(**r.as_dict()) for r in results]


@router.get("/v1/geo/reverse", response_model=GeoPlace, summary="Nombre de un punto del mapa")
async def reverse(
    request: Request,
    container: ContainerDep,
    lat: Annotated[float, Query(ge=-90, le=90)],
    lon: Annotated[float, Query(ge=-180, le=180)],
) -> GeoPlace:
    _limit(container.geo_limiter, request)
    result = await container.geocoding.reverse(lat, lon)
    if result is None:
        raise NotFoundError("No encontramos un nombre para este punto")
    return GeoPlace(**result.as_dict())


@router.post(
    "/v1/areas/ensure",
    response_model=EnsureAreaResponse,
    summary="Explora una zona nueva del mundo si aún no tiene datos",
    description=(
        "Idempotente: si la zona ya está cubierta responde al instante (`covered`). Si no, la "
        "ingiere en vivo desde OpenStreetMap (`explored`) en unos segundos."
    ),
)
async def ensure_area(
    body: EnsureAreaRequest, request: Request, container: ContainerDep
) -> EnsureAreaResponse:
    if await container.coverage.needs_exploration(body.lat, body.lon, body.radius_m):
        _limit(container.explore_limiter, request)  # sólo cuenta lo que realmente explora
    result = await container.coverage.ensure(body.lat, body.lon, body.radius_m)
    return EnsureAreaResponse(**result.as_dict())
