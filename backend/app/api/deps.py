"""Dependencias FastAPI: contenedor, usuario autenticado y rate limiting."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.container import Container
from app.core.errors import RateLimitedError, UnauthorizedError
from app.core.security import CurrentUser, decode_token

_bearer = HTTPBearer(auto_error=False)


def get_container(request: Request) -> Container:
    container: Container = request.app.state.container
    return container


ContainerDep = Annotated[Container, Depends(get_container)]


def get_optional_user(
    container: ContainerDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> CurrentUser | None:
    """Invitado si no hay token; 401 si el token existe pero no es válido."""
    if credentials is None:
        return None
    return decode_token(credentials.credentials, container.settings)


OptionalUser = Annotated[CurrentUser | None, Depends(get_optional_user)]


def get_current_user(user: OptionalUser) -> CurrentUser:
    if user is None:
        raise UnauthorizedError("Inicia sesión para usar esta función")
    return user


RequiredUser = Annotated[CurrentUser, Depends(get_current_user)]


def client_ip(request: Request) -> str:
    """IP del cliente respetando el primer salto de ``X-Forwarded-For`` (Render/HF/Vercel)."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def enforce_ai_rate_limit(request: Request, container: Container) -> None:
    wait = container.ai_limiter.check(client_ip(request))
    if wait:
        raise RateLimitedError(
            f"Demasiadas solicitudes de IA. Intenta de nuevo en {wait} s.", retry_after_s=wait
        )
