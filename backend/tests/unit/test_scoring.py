from __future__ import annotations

import math

import pytest
from pydantic import ValidationError

from app.core.config import ScoringWeights
from app.domain.models import UserContext
from app.domain.scoring import (
    affinity_score,
    budget_match,
    proximity_score,
    quality_score,
    score_candidates,
    semantic_scores,
    tag_affinity,
)
from tests.factories import default_params, make_place


class TestWeights:
    def test_defaults_match_spec(self) -> None:
        w = ScoringWeights()
        assert (w.semantic, w.proximity, w.affinity, w.quality) == (0.40, 0.30, 0.20, 0.10)

    def test_weights_must_sum_one(self) -> None:
        with pytest.raises(ValidationError):
            ScoringWeights(semantic=0.5, proximity=0.5, affinity=0.5, quality=0.0)


class TestProximity:
    def test_zero_distance_is_one(self) -> None:
        assert proximity_score(0, 1500) == 1.0

    def test_half_life(self) -> None:
        assert proximity_score(1500, 1500) == pytest.approx(0.5)

    def test_monotonic_decreasing(self) -> None:
        values = [proximity_score(d, 1500) for d in (0, 100, 1000, 5000, 25000)]
        assert values == sorted(values, reverse=True)
        assert all(0 <= v <= 1 for v in values)


class TestSemantic:
    def test_minmax(self) -> None:
        assert semantic_scores([0.7, 0.8, 0.9]) == pytest.approx([0.0, 0.5, 1.0])

    def test_all_equal_gives_one(self) -> None:
        assert semantic_scores([0.5, 0.5]) == [1.0, 1.0]

    def test_absent(self) -> None:
        assert semantic_scores([None, None]) == [None, None]


class TestAffinity:
    def test_any_of_group(self) -> None:
        score, matched = tag_affinity(
            {"category:cafe", "category:museum"}, frozenset({"category:cafe"})
        )
        assert score == 1.0
        assert matched == ("category:cafe",)

    def test_all_of_group_is_fractional(self) -> None:
        score, _ = tag_affinity({"diet:vegan", "amenity:wifi"}, frozenset({"diet:vegan"}))
        # Dos grupos ALL_OF independientes: diet=1.0, amenity=0.0
        assert score == pytest.approx(0.5)

    def test_no_wanted_tags(self) -> None:
        assert tag_affinity(set(), frozenset({"category:cafe"})) == (None, ())

    @pytest.mark.parametrize(("user", "place", "expected"), [(1, 1, 1.0), (1, 2, 0.5), (1, 3, 0.0)])
    def test_budget(self, user: int, place: int, expected: float) -> None:
        assert budget_match(user, place) == expected

    def test_budget_unknown(self) -> None:
        assert budget_match(2, None) is None

    def test_affinity_combines_tags_and_budget(self) -> None:
        place = make_place(tags={"category:cafe"}, metadata={"price_level": 3})
        ctx = UserContext(wanted_tags=frozenset({"category:cafe"}), budget_level=1)
        score, _ = affinity_score(ctx, place)
        assert score == pytest.approx(0.7 * 1.0 + 0.3 * 0.0)


class TestQuality:
    def test_bayesian_prior_without_ratings(self) -> None:
        q = quality_score(make_place())
        assert q == pytest.approx(0.6 * 3.5 / 5)

    def test_many_good_ratings_beat_one_perfect(self) -> None:
        many = quality_score(make_place(avg_rating=4.6, rating_count=50))
        one = quality_score(make_place(avg_rating=5.0, rating_count=1))
        assert many > one

    def test_completeness_rewarded(self) -> None:
        full = make_place(
            description="x",
            address="y",
            metadata={"opening_hours": "24/7", "website": "w", "wheelchair": "yes"},
        )
        assert quality_score(full) == pytest.approx(0.6 * 0.7 + 0.4)


class TestComposition:
    def test_total_in_unit_interval(self) -> None:
        places = [make_place(distance_m=d, similarity=s) for d, s in [(0, 0.9), (20000, 0.1)]]
        for sp in score_candidates(places, UserContext(), default_params()):
            assert 0.0 <= sp.score.total <= 1.0

    def test_closer_wins_when_semantics_equal(self) -> None:
        near, far = make_place(distance_m=100), make_place(distance_m=4000)
        ranked = score_candidates([far, near], UserContext(), default_params())
        assert ranked[0].place.id == near.id

    def test_semantic_can_outweigh_distance(self) -> None:
        relevant = make_place(distance_m=1500, similarity=0.95)
        irrelevant = make_place(distance_m=200, similarity=0.30)
        ranked = score_candidates([irrelevant, relevant], UserContext(), default_params())
        assert ranked[0].place.id == relevant.id

    def test_weights_change_ordering(self) -> None:
        relevant = make_place(distance_m=1500, similarity=0.95)
        close = make_place(distance_m=50, similarity=0.30)
        prox_heavy = default_params(
            weights=ScoringWeights(semantic=0.05, proximity=0.85, affinity=0.05, quality=0.05)
        )
        ranked = score_candidates([relevant, close], UserContext(), prox_heavy)
        assert ranked[0].place.id == close.id

    def test_missing_signals_are_renormalized(self) -> None:
        """Sin semántica ni afinidad, S = (0.3·prox + 0.1·qual) / 0.4."""
        place = make_place(similarity=None, distance_m=0)
        [sp] = score_candidates([place], UserContext(), default_params())
        expected = (0.3 * 1.0 + 0.1 * sp.score.quality) / 0.4
        assert sp.score.semantic is None and sp.score.affinity is None
        assert sp.score.total == pytest.approx(expected, abs=1e-4)

    def test_dismissed_penalty(self) -> None:
        a, b = make_place(), make_place()
        ctx = UserContext(dismissed_place_ids=frozenset({a.id}))
        ranked = score_candidates([a, b], ctx, default_params())
        penalized = next(s for s in ranked if s.place.id == a.id)
        normal = next(s for s in ranked if s.place.id == b.id)
        assert penalized.score.penalty == 0.3
        assert math.isclose(penalized.score.total, round(normal.score.total * 0.3, 4), abs_tol=1e-4)
        assert ranked[-1].place.id == a.id
