"""Recursos del usuario autenticado: perfil, interacciones y colecciones."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Response, status

from app.api.deps import ContainerDep, RequiredUser
from app.schemas.profile import (
    CollectionIn,
    CollectionItemIn,
    CollectionOut,
    InteractionIn,
    InteractionOut,
    Preferences,
    ProfileOut,
)

router = APIRouter(prefix="/v1/me", tags=["me"])


@router.get("/profile", response_model=ProfileOut, summary="Perfil y preferencias")
async def get_profile(user: RequiredUser, container: ContainerDep) -> ProfileOut:
    return await container.profiles.get(user.id)


@router.put("/profile", response_model=ProfileOut, summary="Actualiza gustos explícitos (RF-02)")
async def put_profile(body: Preferences, user: RequiredUser, container: ContainerDep) -> ProfileOut:
    return await container.profiles.update(user.id, body)


@router.post(
    "/interactions",
    response_model=InteractionOut,
    status_code=status.HTTP_201_CREATED,
    summary="Registra feedback: view, save, visit, dismiss, review (RF-08)",
)
async def add_interaction(
    body: InteractionIn, user: RequiredUser, container: ContainerDep
) -> InteractionOut:
    return await container.feedback.record(user.id, body)


@router.get("/interactions", response_model=list[InteractionOut], summary="Historial reciente")
async def list_interactions(user: RequiredUser, container: ContainerDep) -> list[InteractionOut]:
    rows = await container.interactions.list_for_user(user.id)
    return [
        InteractionOut(
            id=r.id,
            place_id=r.place_id,
            type=r.interaction_type,
            rating=r.rating,
            review_text=r.review_text,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/collections", response_model=list[CollectionOut], summary="Mis colecciones")
async def list_collections(user: RequiredUser, container: ContainerDep) -> list[CollectionOut]:
    return await container.collections.list(user.id)


@router.post(
    "/collections",
    response_model=CollectionOut,
    status_code=status.HTTP_201_CREATED,
    summary="Crea una colección",
)
async def create_collection(
    body: CollectionIn, user: RequiredUser, container: ContainerDep
) -> CollectionOut:
    return await container.collections.create(user.id, body.name)


@router.delete(
    "/collections/{collection_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response
)
async def delete_collection(
    collection_id: UUID, user: RequiredUser, container: ContainerDep
) -> None:
    await container.collections.delete(user.id, collection_id)


@router.post(
    "/collections/{collection_id}/places",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Guarda un lugar (cuenta como interacción 'save')",
)
async def add_to_collection(
    collection_id: UUID, body: CollectionItemIn, user: RequiredUser, container: ContainerDep
) -> None:
    await container.collections.add_place(user.id, collection_id, body.place_id)


@router.delete(
    "/collections/{collection_id}/places/{place_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
async def remove_from_collection(
    collection_id: UUID, place_id: UUID, user: RequiredUser, container: ContainerDep
) -> None:
    await container.collections.remove_place(user.id, collection_id, place_id)
