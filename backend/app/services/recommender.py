"""Caso de uso central: recomendación híbrida (RF-04, RF-05, RN-01..RN-03, RN-06).

Pipeline:  vector de intención → candidatos (1 consulta SQL) → filtro "abierto ahora"
→ scoring RN-01 (+ penalización por descarte) → MMR RN-03 → [explicaciones RF-06].
"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.core.config import ScoringWeights, Settings
from app.core.sanitize import sanitize_user_text
from app.domain.intent import Intent, parse_intent
from app.domain.mmr import diversify
from app.domain.models import PlaceCandidate, ScoredPlace, UserContext
from app.domain.opening_hours import is_open
from app.domain.scoring import ScoringParams, score_candidates
from app.domain.taxonomy import BUDGET_LEVEL
from app.domain.vectors import Vector, blend
from app.observability.telemetry import LogTelemetry, Telemetry
from app.observability.timing import Timings
from app.repositories.interactions import InteractionsRepository
from app.repositories.places import CandidateQuery, PlacesRepository
from app.schemas.places import PlaceSummary, TagOut
from app.schemas.recommendations import (
    ExplanationItem,
    ExplanationOut,
    ExplanationRequest,
    ExplanationResponse,
    RecommendationItem,
    RecommendationMeta,
    RecommendationRequest,
    RecommendationResponse,
    ScoreOut,
)
from app.services.embeddings import Embedder
from app.services.profile_service import ProfileContext, ProfileService
from app.services.timezones import tz_for


class Explainer(Protocol):
    async def explain(
        self, items: Sequence[ScoredPlace], query: str | None, profile: ProfileContext
    ) -> dict[UUID, ExplanationOut]: ...


class RecommenderService:
    def __init__(
        self,
        places: PlacesRepository,
        interactions: InteractionsRepository,
        profiles: ProfileService,
        embedder: Embedder,
        settings: Settings,
        explainer: Explainer | None = None,
        telemetry: Telemetry | None = None,
    ) -> None:
        self._places = places
        self._interactions = interactions
        self._profiles = profiles
        self._embedder = embedder
        self._settings = settings
        self._explainer = explainer
        self._telemetry = telemetry or LogTelemetry()

    async def recommend(
        self, req: RecommendationRequest, user_id: UUID | None, *, now: datetime | None = None
    ) -> RecommendationResponse:
        s = self._settings
        timings = Timings()
        weights = req.weights or s.weights
        query = sanitize_user_text(req.query, s.max_query_chars)
        intent = parse_intent(query)

        with timings.track("profile"):
            profile, dismissed = await asyncio.gather(
                self._profile_for(req, user_id), self._dismissed(user_id)
            )

        with timings.track("embedding"):
            query_vec = await self._query_vector(query, profile.vector)

        radius = (
            None if req.explore_city else (req.radius_m or profile.radius_m or s.default_radius_m)
        )
        radius = None if radius is None else min(radius, s.max_radius_m)

        with timings.track("candidates"):
            candidates = await self._places.candidates(
                CandidateQuery(
                    lat=req.lat,
                    lon=req.lon,
                    query_vector=query_vec,
                    radius_m=radius,
                    categories=[c.value for c in req.categories] if req.categories else None,
                    required_tags=req.required_tags,
                    limit=s.candidate_pool_size,
                    semantic_weight=weights.semantic,
                    proximity_weight=weights.proximity,
                    half_life_m=s.proximity_half_life_m,
                )
            )

        tz = tz_for(req.lat, req.lon, s.default_timezone)
        open_now = req.open_now or intent.open_now
        with timings.track("ranking"):
            local_now = (now or datetime.now(tz)).astimezone(tz)
            open_flags = {
                c.id: is_open(c.metadata.get("opening_hours"), local_now) for c in candidates
            }
            if open_now:  # se excluyen sólo los cerrados con certeza; desconocidos se conservan
                candidates = [c for c in candidates if open_flags[c.id] is not False]
            ranked = self._rank(candidates, req, profile, intent, dismissed, weights)

        explanations: dict[UUID, ExplanationOut] = {}
        if req.explain and self._explainer and ranked:
            with timings.track("explanations"):
                explanations = await self._explainer.explain(
                    ranked[: s.explain_top_k], query, profile
                )

        meta = RecommendationMeta(
            mode="city" if radius is None else "radius",
            radius_m=radius,
            candidates=len(candidates),
            personalized=profile.vector is not None or bool(profile.wanted_tags),
            query=query,
            understood=intent.labels,
            open_now_applied=open_now,
            timezone=str(tz),
            weights=weights,
            timings_ms=timings.as_dict(),
        )
        self._telemetry.search(
            timings_ms=meta.timings_ms,
            metadata={"mode": meta.mode, "candidates": meta.candidates, "results": len(ranked),
                      "personalized": meta.personalized, "has_query": query is not None},
        )  # fmt: skip
        return RecommendationResponse(
            results=[
                to_item(i + 1, sp, open_flags.get(sp.place.id), explanations.get(sp.place.id))
                for i, sp in enumerate(ranked)
            ],
            meta=meta,
        )

    async def explain_places(
        self, req: ExplanationRequest, user_id: UUID | None
    ) -> ExplanationResponse:
        """Explicaciones bajo demanda para lugares ya mostrados (ADR-005: fuera de la ruta crítica)."""
        timings = Timings()
        query = sanitize_user_text(req.query, self._settings.max_query_chars)
        intent = parse_intent(query)
        profile = await self._profile_for(req, user_id)
        with timings.track("candidates"):
            candidates = await self._places.get_many(req.place_ids, (req.lat, req.lon))
        ctx = UserContext(
            wanted_tags=profile.wanted_tags | intent.tags,
            budget_level=intent.budget_level or profile.budget_level,
        )
        scored = score_candidates(candidates, ctx, self._params(self._settings.weights))
        by_id = {sp.place.id: sp for sp in scored}
        ordered = [by_id[pid] for pid in req.place_ids if pid in by_id]
        explanations: dict[UUID, ExplanationOut] = {}
        if self._explainer and ordered:
            with timings.track("explanations"):
                explanations = await self._explainer.explain(ordered, query, profile)
        return ExplanationResponse(
            items=[
                ExplanationItem(place_id=pid, explanation=explanations[pid])
                for pid in req.place_ids
                if pid in explanations
            ],
            timings_ms=timings.as_dict(),
        )

    # ------------------------------------------------------------------

    def _rank(
        self,
        candidates: list[PlaceCandidate],
        req: RecommendationRequest,
        profile: ProfileContext,
        intent: Intent,
        dismissed: frozenset[UUID],
        weights: ScoringWeights,
    ) -> list[ScoredPlace]:
        s = self._settings
        budget = BUDGET_LEVEL[req.budget] if req.budget else intent.budget_level
        ctx = UserContext(
            wanted_tags=profile.wanted_tags | intent.tags,
            budget_level=budget or profile.budget_level,
            dismissed_place_ids=dismissed,
        )
        scored = score_candidates(candidates, ctx, self._params(weights))
        return diversify(
            scored,
            lam=s.mmr_lambda,
            window=s.mmr_window,
            near_m=s.mmr_near_distance_m,
            limit=req.limit,
        )

    async def _profile_for(
        self, req: RecommendationRequest | ExplanationRequest, user_id: UUID | None
    ) -> ProfileContext:
        prefs = getattr(req, "preferences", None)
        if user_id is None and prefs is not None:
            return await self._profiles.context_from_preferences(prefs)
        return await self._profiles.context(user_id)

    def _params(self, weights: ScoringWeights) -> ScoringParams:
        return ScoringParams(
            weights=weights,
            proximity_half_life_m=self._settings.proximity_half_life_m,
            dismiss_penalty=self._settings.dismiss_penalty,
        )

    async def _query_vector(self, query: str | None, profile_vec: Vector | None) -> Vector | None:
        q_vec = await asyncio.to_thread(self._embedder.embed_query, query) if query else None
        alpha = self._settings.query_profile_blend
        return blend([(q_vec, alpha), (profile_vec, 1 - alpha)])

    async def _dismissed(self, user_id: UUID | None) -> frozenset[UUID]:
        if user_id is None:
            return frozenset()
        return await self._interactions.dismissed_place_ids(
            user_id, self._settings.dismiss_ttl_days
        )


def to_item(
    rank: int, sp: ScoredPlace, open_now: bool | None, explanation: ExplanationOut | None
) -> RecommendationItem:
    sc = sp.score
    return RecommendationItem(
        rank=rank,
        place=PlaceSummary.from_candidate(sp.place),
        distance_m=round(sp.place.distance_m, 1),
        open_now=open_now,
        score=ScoreOut(
            total=sc.total,
            semantic=sc.semantic,
            proximity=sc.proximity,
            affinity=sc.affinity,
            quality=sc.quality,
            penalty=sc.penalty,
        ),
        matched_tags=[TagOut.of(t) for t in sp.matched_tags],
        explanation=explanation,
    )
