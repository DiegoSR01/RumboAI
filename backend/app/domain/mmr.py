"""RN-03 · Diversificación con Maximal Marginal Relevance.

    MMR(p) = λ · score(p) − (1 − λ) · max_{s ∈ S_ventana} redundancia(p, s)

donde ``S_ventana`` son los primeros ``window`` resultados ya elegidos (Top-3 por
especificación). La redundancia penaliza:
  - misma cadena/marca → redundancia total (1.0),
  - a menos de ``near_m`` metros → 0.5,
  - misma subcategoría  → 0.1 (leve: si la persona pide "cafetería", que todas compartan
    subcategoría es lo esperado; sólo desempata a favor de la variedad),
acumulables hasta 1.0. Así evitamos "5 cafeterías de la misma cadena" en el Top-5
sin descartar resultados ni contradecir la intención: sólo se reordenan.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.domain.geo import haversine_m
from app.domain.models import PlaceCandidate, ScoredPlace

SAME_SUBCATEGORY_PENALTY = 0.1
NEARBY_PENALTY = 0.5


def redundancy(a: PlaceCandidate, b: PlaceCandidate, near_m: float) -> float:
    if a.brand and b.brand and a.brand.casefold() == b.brand.casefold():
        return 1.0
    r = 0.0
    if a.subcategory and a.subcategory == b.subcategory:
        r += SAME_SUBCATEGORY_PENALTY
    if haversine_m(a.lat, a.lon, b.lat, b.lon) < near_m:
        r += NEARBY_PENALTY
    return min(r, 1.0)


def diversify(
    ranked: Sequence[ScoredPlace],
    *,
    lam: float,
    window: int,
    near_m: float,
    limit: int | None = None,
) -> list[ScoredPlace]:
    """Reordena ``ranked`` (orden desc por score) aplicando MMR voraz.

    Complejidad O(n · window) por paso; con ``window`` pequeño es lineal en la práctica.
    """
    remaining = list(ranked)
    target = len(remaining) if limit is None else min(limit, len(remaining))
    selected: list[ScoredPlace] = []
    while remaining and len(selected) < target:
        anchors = selected[:window]
        best_idx, best_val = 0, float("-inf")
        for i, cand in enumerate(remaining):
            red = max((redundancy(cand.place, s.place, near_m) for s in anchors), default=0.0)
            val = lam * cand.score.total - (1 - lam) * red
            if val > best_val:  # estricto: en empate se respeta el orden original
                best_idx, best_val = i, val
        selected.append(remaining.pop(best_idx))
    return selected
