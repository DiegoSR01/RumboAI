"""RN-07 · Frescura y deduplicación de lugares.

Dos registros son el mismo lugar si:
  1. comparten ``osm_id``, o
  2. su nombre normalizado tiene similitud Jaro-Winkler > 0.85 **y** están a < 30 m.

La deduplicación por lotes usa una rejilla espacial (celdas de ~30 m) para comparar sólo
vecinos: O(n) esperado en vez de O(n²).
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Callable, Iterable, Sequence
from typing import Protocol, TypeVar

from rapidfuzz.distance import JaroWinkler

from app.domain.geo import haversine_m

NAME_SIMILARITY_THRESHOLD = 0.85
MAX_DISTANCE_M = 30.0
_CELL_DEG = MAX_DISTANCE_M / 111_320  # grados de latitud ≈ 30 m

_STOPWORDS = {"el", "la", "los", "las", "de", "del", "y", "the", "cafe", "café", "restaurante"}
_NON_ALNUM = re.compile(r"[^a-z0-9 ]+")


class Locatable(Protocol):
    @property
    def osm_id(self) -> int | None: ...
    @property
    def name(self) -> str: ...
    @property
    def lat(self) -> float: ...
    @property
    def lon(self) -> float: ...


T = TypeVar("T", bound=Locatable)


def normalize_name(name: str) -> str:
    """Minúsculas, sin acentos, sin puntuación ni palabras vacías."""
    ascii_ = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    tokens = _NON_ALNUM.sub(" ", ascii_.lower()).split()
    meaningful = [t for t in tokens if t not in _STOPWORDS]
    return " ".join(meaningful or tokens)


def name_similarity(a: str, b: str) -> float:
    return JaroWinkler.normalized_similarity(normalize_name(a), normalize_name(b))


def is_duplicate(a: Locatable, b: Locatable) -> bool:
    if a.osm_id is not None and a.osm_id == b.osm_id:
        return True
    if haversine_m(a.lat, a.lon, b.lat, b.lon) >= MAX_DISTANCE_M:
        return False
    return name_similarity(a.name, b.name) > NAME_SIMILARITY_THRESHOLD


def deduplicate(records: Iterable[T], *, prefer: Callable[[T, T], T] | None = None) -> list[T]:
    """Elimina duplicados conservando el primero (o el elegido por ``prefer``)."""
    grid: dict[tuple[int, int], list[int]] = {}
    kept: list[T] = []
    for rec in records:
        cell = _cell(rec.lat, rec.lon)
        dup_idx = _find_neighbor(rec, kept, grid, cell)
        if dup_idx is None:
            grid.setdefault(cell, []).append(len(kept))
            kept.append(rec)
        elif prefer is not None:
            kept[dup_idx] = prefer(kept[dup_idx], rec)
    return kept


def _cell(lat: float, lon: float) -> tuple[int, int]:
    return math.floor(lat / _CELL_DEG), math.floor(lon / _CELL_DEG)


def _find_neighbor(
    rec: T, kept: Sequence[T], grid: dict[tuple[int, int], list[int]], cell: tuple[int, int]
) -> int | None:
    cy, cx = cell
    for dy in (-1, 0, 1):
        # La celda en longitud se estrecha con la latitud; ±2 cubre hasta ~60° de latitud.
        for dx in (-2, -1, 0, 1, 2):
            for idx in grid.get((cy + dy, cx + dx), ()):
                if is_duplicate(rec, kept[idx]):
                    return idx
    return None
