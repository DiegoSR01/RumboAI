"""RN-01 · Fórmula de scoring híbrido.

    S = w1·S_semántica + w2·S_proximidad + w3·S_afinidad + w4·S_calidad,   S ∈ [0, 1]

Cada componente está normalizado en [0, 1]. Cuando una señal no existe para la petición
(p. ej. invitado sin consulta ni perfil → no hay S_semántica) su peso se redistribuye
proporcionalmente entre las señales disponibles, de modo que S sigue en [0, 1] y el
orden no queda sesgado por un cero artificial.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from app.core.config import ScoringWeights
from app.domain.models import PlaceCandidate, ScoreBreakdown, ScoredPlace, UserContext
from app.domain.taxonomy import ALL_OF_GROUPS, ANY_OF_GROUPS, split_tag

# --- Parámetros de calidad (promedio bayesiano) -----------------------------
RATING_PRIOR_MEAN = 3.5
RATING_PRIOR_WEIGHT = 5
COMPLETENESS_FIELDS = ("description", "address", "opening_hours", "contact", "wheelchair")

# --- Parámetros de afinidad --------------------------------------------------
TAG_WEIGHT = 0.7
BUDGET_WEIGHT = 0.3


@dataclass(frozen=True, slots=True)
class ScoringParams:
    weights: ScoringWeights
    proximity_half_life_m: float
    dismiss_penalty: float


# ---------------------------------------------------------------------------
# Componentes individuales
# ---------------------------------------------------------------------------


def proximity_score(distance_m: float, half_life_m: float) -> float:
    """Decaimiento exponencial: 1.0 en el usuario, 0.5 a ``half_life_m``."""
    if distance_m <= 0:
        return 1.0
    return math.exp(-math.log(2) * distance_m / half_life_m)


def semantic_scores(similarities: Sequence[float | None]) -> list[float | None]:
    """Normaliza similitudes coseno por min-max dentro del conjunto de candidatos.

    Los modelos de embeddings comprimen las similitudes en rangos estrechos (e5: ~0.75-0.9);
    la normalización relativa hace que la señal discrimine igual sin importar el modelo.
    """
    present = [s for s in similarities if s is not None]
    if not present:
        return [None] * len(similarities)
    lo, hi = min(present), max(present)
    span = hi - lo
    return [None if s is None else (1.0 if span < 1e-9 else (s - lo) / span) for s in similarities]


def tag_affinity(
    wanted: Iterable[str], place_tags: frozenset[str]
) -> tuple[float | None, tuple[str, ...]]:
    """Afinidad de etiquetas por grupo (ANY_OF / ALL_OF) y lista de coincidencias.

    Devuelve ``(None, ())`` si el usuario no expresó etiquetas.
    """
    by_group: dict[str, set[str]] = {}
    for t in wanted:
        by_group.setdefault(split_tag(t)[0], set()).add(t)
    if not by_group:
        return None, ()

    group_scores: list[float] = []
    matched: list[str] = []
    for group, tags in sorted(by_group.items()):
        hits = tags & place_tags
        matched.extend(sorted(hits))
        if group in ANY_OF_GROUPS:
            group_scores.append(1.0 if hits else 0.0)
        elif group in ALL_OF_GROUPS:
            group_scores.append(len(hits) / len(tags))
        else:  # grupos libres: cobertura simple
            group_scores.append(len(hits) / len(tags))
    return sum(group_scores) / len(group_scores), tuple(matched)


def budget_match(user_level: int | None, place_level: int | None) -> float | None:
    """1.0 si coincide, 0.5 a un nivel de distancia, 0.0 a dos. ``None`` si no hay dato."""
    if user_level is None or place_level is None:
        return None
    return 1.0 - abs(user_level - place_level) / 2.0


def affinity_score(ctx: UserContext, place: PlaceCandidate) -> tuple[float | None, tuple[str, ...]]:
    tags, matched = tag_affinity(ctx.wanted_tags, place.tags)
    budget = budget_match(ctx.budget_level, _price_level(place))
    return _weighted_mean([(tags, TAG_WEIGHT), (budget, BUDGET_WEIGHT)]), matched


def quality_score(place: PlaceCandidate) -> float:
    """60 % valoración bayesiana interna + 40 % completitud de la ficha."""
    n = place.rating_count
    bayes = (RATING_PRIOR_WEIGHT * RATING_PRIOR_MEAN + n * place.avg_rating) / (
        RATING_PRIOR_WEIGHT + n
    )
    return 0.6 * (bayes / 5.0) + 0.4 * completeness(place)


def completeness(place: PlaceCandidate) -> float:
    md = place.metadata
    present = {
        "description": bool(place.description),
        "address": bool(place.address),
        "opening_hours": bool(md.get("opening_hours")),
        "contact": bool(md.get("website") or md.get("phone")),
        "wheelchair": md.get("wheelchair") is not None,
    }
    return sum(present[f] for f in COMPLETENESS_FIELDS) / len(COMPLETENESS_FIELDS)


# ---------------------------------------------------------------------------
# Composición
# ---------------------------------------------------------------------------


def score_candidates(
    candidates: Sequence[PlaceCandidate], ctx: UserContext, params: ScoringParams
) -> list[ScoredPlace]:
    """Aplica RN-01 + penalización por descarte y devuelve la lista ordenada desc."""
    w = params.weights
    semantics = semantic_scores([c.similarity for c in candidates])
    scored: list[ScoredPlace] = []
    for cand, sem in zip(candidates, semantics, strict=True):
        prox = proximity_score(cand.distance_m, params.proximity_half_life_m)
        aff, matched = affinity_score(ctx, cand)
        qual = quality_score(cand)
        base = _weighted_mean(
            [(sem, w.semantic), (prox, w.proximity), (aff, w.affinity), (qual, w.quality)]
        )
        penalty = params.dismiss_penalty if cand.id in ctx.dismissed_place_ids else 1.0
        total = _clamp01((base or 0.0) * penalty)
        scored.append(
            ScoredPlace(
                place=cand,
                score=ScoreBreakdown(
                    semantic=_round(sem),
                    proximity=round(prox, 4),
                    affinity=_round(aff),
                    quality=round(qual, 4),
                    penalty=penalty,
                    total=round(total, 4),
                ),
                matched_tags=matched,
            )
        )
    scored.sort(key=lambda s: s.score.total, reverse=True)
    return scored


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _price_level(place: PlaceCandidate) -> int | None:
    level = place.metadata.get("price_level")
    return int(level) if isinstance(level, int | float) and 1 <= level <= 3 else None


def _weighted_mean(parts: Iterable[tuple[float | None, float]]) -> float | None:
    avail = [(v, w) for v, w in parts if v is not None and w > 0]
    total_w = sum(w for _, w in avail)
    if total_w == 0:
        return None
    return sum(v * w for v, w in avail) / total_w


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def _round(x: float | None) -> float | None:
    return None if x is None else round(x, 4)
