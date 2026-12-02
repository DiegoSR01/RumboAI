from __future__ import annotations

import numpy as np
import pytest

from app.domain.learning import effective_profile, interaction_eta, update_implicit
from app.domain.vectors import as_vector, blend, cosine, normalize

WEIGHTS = {"save": 0.15, "visit": 0.25, "high_rating": 0.30}
E1 = as_vector([1.0, 0.0, 0.0])
E2 = as_vector([0.0, 1.0, 0.0])


@pytest.mark.parametrize(
    ("kind", "rating", "eta"),
    [
        ("save", None, 0.15),
        ("visit", None, 0.25),
        ("review", 5, 0.30),
        ("review", 4, 0.30),
        ("review", 3, 0.0),
        ("visit", 5, 0.30),  # se toma la señal más fuerte
        ("dismiss", None, 0.0),
        ("view", None, 0.0),
    ],
)
def test_eta_matches_rn04(kind: str, rating: int | None, eta: float) -> None:
    assert interaction_eta(kind, rating, WEIGHTS) == eta


def test_update_moves_towards_place_proportionally() -> None:
    updated = update_implicit(E1, None, E2, 0.25)
    assert updated is not None
    assert np.linalg.norm(updated) == pytest.approx(1.0)
    assert cosine(updated, E2) > 0
    assert cosine(updated, E1) > cosine(updated, E2)  # η < 0.5 conserva la historia


def test_update_bootstraps_from_base() -> None:
    updated = update_implicit(None, E1, E2, 0.15)
    assert updated is not None and cosine(updated, E1) > 0.9


def test_update_from_nothing_is_place() -> None:
    updated = update_implicit(None, None, E2 * 3, 0.15)
    assert updated is not None and cosine(updated, E2) == pytest.approx(1.0)


def test_zero_eta_is_noop() -> None:
    assert update_implicit(E1, None, E2, 0.0) is E1


def test_base_preferences_survive_many_interactions() -> None:
    """RN-04: aunque el implícito converja a otro gusto, la base sigue pesando."""
    implicit = None
    for _ in range(50):
        implicit = update_implicit(implicit, E1, E2, 0.30)
    eff = effective_profile(E1, implicit, base_weight=0.6)
    assert eff is not None and cosine(eff, E1) > 0.6


def test_blend_ignores_missing() -> None:
    assert blend([(None, 1.0)]) is None
    v = blend([(E1, 0.7), (None, 0.3)])
    assert v is not None and cosine(v, E1) == pytest.approx(1.0)


def test_normalize_zero_vector() -> None:
    z = as_vector([0, 0, 0])
    assert normalize(z) is z
