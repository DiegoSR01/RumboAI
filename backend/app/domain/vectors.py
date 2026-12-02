"""Álgebra mínima de vectores de embedding (L2-normalizados, float32)."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

Vector = NDArray[np.float32]


def as_vector(values: Sequence[float] | NDArray[np.floating]) -> Vector:
    return np.asarray(values, dtype=np.float32)


def normalize(v: Vector) -> Vector:
    norm = float(np.linalg.norm(v))
    return v if norm == 0.0 else (v / norm).astype(np.float32)


def blend(weighted: Sequence[tuple[Vector | None, float]]) -> Vector | None:
    """Combinación lineal normalizada ignorando vectores ausentes.

    ``blend([(query, 0.7), (profile, 0.3)])`` → si falta el perfil, devuelve la consulta.
    """
    parts = [(v, w) for v, w in weighted if v is not None and w > 0]
    if not parts:
        return None
    acc = np.zeros_like(parts[0][0], dtype=np.float32)
    for v, w in parts:
        acc += w * normalize(v)
    return normalize(acc)


def cosine(a: Vector, b: Vector) -> float:
    na, nb = float(np.linalg.norm(a)), float(np.linalg.norm(b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return float(np.dot(a, b) / (na * nb))
