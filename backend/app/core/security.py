"""Verificación de JWT emitidos por Supabase Auth (RF-01).

El frontend gestiona registro/login (correo + OAuth GitHub/Google) con Supabase; el backend
sólo valida el token y usa el claim ``sub`` como ``user_id``. Soporta:

* HS256 con el *JWT secret* del proyecto (proyectos clásicos de Supabase), y
* RS256/ES256 vía JWKS (``https://<ref>.supabase.co/auth/v1/.well-known/jwks.json``).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from uuid import UUID

import jwt

from app.core.config import Settings
from app.core.errors import UnauthorizedError


@dataclass(frozen=True, slots=True)
class CurrentUser:
    id: UUID
    email: str | None = None


@lru_cache
def _jwks_client(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(url, cache_keys=True, lifespan=3600)


def decode_token(token: str, settings: Settings) -> CurrentUser:
    if not settings.auth_enabled:
        raise UnauthorizedError("La autenticación no está configurada en el servidor")
    try:
        header = jwt.get_unverified_header(token)
        alg = header.get("alg", "")
        if alg not in settings.jwt_algorithms:
            raise UnauthorizedError(f"Algoritmo no permitido: {alg}")
        if alg.startswith("HS"):
            if not settings.jwt_secret:
                raise UnauthorizedError("Token HS* recibido pero no hay secreto configurado")
            key: object = settings.jwt_secret
        else:
            if not settings.jwt_jwks_url:
                raise UnauthorizedError("Token asimétrico recibido pero no hay JWKS configurado")
            key = _jwks_client(settings.jwt_jwks_url).get_signing_key_from_jwt(token).key
        claims = jwt.decode(
            token,
            key,  # type: ignore[arg-type]
            algorithms=[alg],
            audience=settings.jwt_audience,
            options={"require": ["exp", "sub"]},
        )
        return CurrentUser(id=UUID(claims["sub"]), email=claims.get("email"))
    except UnauthorizedError:
        raise
    except (jwt.PyJWTError, ValueError) as exc:
        raise UnauthorizedError(f"Token inválido: {exc}") from exc
