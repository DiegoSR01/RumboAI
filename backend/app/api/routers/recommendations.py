"""Endpoints del motor de recomendación."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.api.deps import ContainerDep, OptionalUser, enforce_ai_rate_limit
from app.schemas.recommendations import (
    ExplanationRequest,
    ExplanationResponse,
    RecommendationRequest,
    RecommendationResponse,
)

router = APIRouter(prefix="/v1/recommendations", tags=["recommendations"])


@router.post(
    "",
    response_model=RecommendationResponse,
    summary="Recomendaciones híbridas (geo + semántica + perfil)",
    description=(
        "Disponible para invitados. Con token Supabase se personaliza con el perfil, "
        "se penalizan los lugares descartados y se aprende de las interacciones."
    ),
)
async def recommend(
    body: RecommendationRequest, request: Request, container: ContainerDep, user: OptionalUser
) -> RecommendationResponse:
    if body.explain:
        enforce_ai_rate_limit(request, container)
    return await container.recommender.recommend(body, user.id if user else None)


@router.post(
    "/explanations",
    response_model=ExplanationResponse,
    summary="Explicaciones RAG bajo demanda para lugares ya listados (RF-06)",
    description=(
        "Pensado para cargarse después de pintar resultados. Timeout de 3 s con respaldo "
        "por plantilla (RN-06) y verificación de grounding (RN-05). Limitado por IP."
    ),
)
async def explain(
    body: ExplanationRequest, request: Request, container: ContainerDep, user: OptionalUser
) -> ExplanationResponse:
    enforce_ai_rate_limit(request, container)
    return await container.recommender.explain_places(body, user.id if user else None)
