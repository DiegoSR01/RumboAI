"""Sondas de salud: liveness (proceso vivo) y readiness (base de datos y catálogo)."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.api.deps import ContainerDep

router = APIRouter(tags=["health"])


@router.get("/health", summary="Liveness")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready", summary="Readiness")
async def ready(container: ContainerDep) -> JSONResponse:
    try:
        places = await container.places.count()
    except Exception as exc:
        return JSONResponse({"status": "unavailable", "detail": str(exc)}, status_code=503)
    return JSONResponse(
        {
            "status": "ok",
            "places": places,
            "embedding_model": container.embedder.model_name,
            "llm": container.settings.llm_provider if container.explainer else "disabled",
        }
    )
