"""RN-04 · Aprendizaje implícito de preferencias.

El perfil se modela con dos vectores:

* ``base``     — gustos explícitos declarados en el onboarding (RF-02). Nunca se toca
                 por interacciones: es la garantía de "no borrar preferencias base".
* ``implicit`` — media móvil exponencial de los lugares con interacción positiva:
                 ``implicit ← normalize((1 − η)·implicit + η·lugar)``

El vector efectivo usado en búsqueda es ``blend(base·β, implicit·(1 − β))``.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.domain.vectors import Vector, blend, normalize

HIGH_RATING_THRESHOLD = 4


def interaction_eta(
    interaction_type: str, rating: int | None, weights: Mapping[str, float]
) -> float:
    """Tasa de aprendizaje η de una interacción (0 si no es positiva).

    Si coinciden varias señales (p. ej. ``visit`` con calificación 5) se toma la mayor.
    """
    candidates = [weights.get(interaction_type, 0.0)]
    if rating is not None and rating >= HIGH_RATING_THRESHOLD:
        candidates.append(weights.get("high_rating", 0.0))
    return max(candidates)


def update_implicit(
    implicit: Vector | None, base: Vector | None, place: Vector, eta: float
) -> Vector | None:
    """Actualiza el vector implícito. Arranca desde ``base`` si aún no existe."""
    if eta <= 0:
        return implicit
    prev = implicit if implicit is not None else base
    if prev is None:
        return normalize(place)
    return normalize((1 - eta) * normalize(prev) + eta * normalize(place))


def effective_profile(
    base: Vector | None, implicit: Vector | None, base_weight: float
) -> Vector | None:
    return blend([(base, base_weight), (implicit, 1 - base_weight)])
