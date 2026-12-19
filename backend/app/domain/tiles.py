"""Rejilla geográfica para la cobertura bajo demanda (celdas de ~3 km).

Una celda se identifica por ``"<fila>:<columna>"`` = ``floor(lat/0.03):floor(lon/0.03)``.
Es estable, no depende de librerías externas y su tamaño mantiene cada consulta a
Overpass acotada incluso en ciudades densas.
"""

from __future__ import annotations

import math
from collections.abc import Iterable

TILE_DEG = 0.03
_M_PER_DEG_LAT = 111_320.0


def tile_of(lat: float, lon: float) -> str:
    return f"{math.floor(lat / TILE_DEG)}:{math.floor(lon / TILE_DEG)}"


def tile_bbox(key: str) -> tuple[float, float, float, float]:
    """(sur, oeste, norte, este) de la celda."""
    row, col = (int(p) for p in key.split(":"))
    return row * TILE_DEG, col * TILE_DEG, (row + 1) * TILE_DEG, (col + 1) * TILE_DEG


def tiles_for_radius(lat: float, lon: float, radius_m: float) -> list[str]:
    """Celdas que intersectan el cuadrado que circunscribe el círculo (lat, lon, radio)."""
    dlat = radius_m / _M_PER_DEG_LAT
    dlon = radius_m / (_M_PER_DEG_LAT * max(math.cos(math.radians(lat)), 0.01))
    r0, r1 = math.floor((lat - dlat) / TILE_DEG), math.floor((lat + dlat) / TILE_DEG)
    c0, c1 = math.floor((lon - dlon) / TILE_DEG), math.floor((lon + dlon) / TILE_DEG)
    return [f"{r}:{c}" for r in range(r0, r1 + 1) for c in range(c0, c1 + 1)]


def tiles_inside(south: float, west: float, north: float, east: float) -> list[str]:
    """Celdas contenidas por completo en el bbox (para marcar zonas ingeridas por el ETL)."""
    r0, r1 = math.ceil(south / TILE_DEG), math.floor(north / TILE_DEG) - 1
    c0, c1 = math.ceil(west / TILE_DEG), math.floor(east / TILE_DEG) - 1
    return [f"{r}:{c}" for r in range(r0, r1 + 1) for c in range(c0, c1 + 1)]


def union_bbox(keys: Iterable[str]) -> tuple[float, float, float, float]:
    boxes = [tile_bbox(k) for k in keys]
    if not boxes:
        raise ValueError("Se requiere al menos una celda")
    return (
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )
