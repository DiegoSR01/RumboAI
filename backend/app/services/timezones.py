"""Zona horaria a partir de coordenadas (para "abierto ahora" en cualquier país)."""

from __future__ import annotations

from functools import lru_cache
from typing import Any
from zoneinfo import ZoneInfo


@lru_cache(maxsize=1)
def _finder() -> Any:
    from timezonefinder import TimezoneFinder  # carga perezosa de sus datos

    return TimezoneFinder(in_memory=True)


@lru_cache(maxsize=4096)
def _tz_name(lat2: float, lon2: float) -> str | None:
    name: str | None = _finder().timezone_at(lat=lat2, lng=lon2)
    return name


def tz_for(lat: float, lon: float, default: str) -> ZoneInfo:
    """Zona IANA del punto (redondeado a ~1 km para aprovechar la caché)."""
    name = _tz_name(round(lat, 2), round(lon, 2)) or default
    try:
        return ZoneInfo(name)
    except (KeyError, ValueError):
        return ZoneInfo(default)
