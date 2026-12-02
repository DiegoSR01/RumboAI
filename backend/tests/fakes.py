"""Dobles de prueba para puertos externos (LLM, caché, telemetría)."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Callable, Sequence
from typing import Any
from uuid import UUID

from app.llm.client import LLMError
from app.repositories.explanations import CachedExplanation

Responder = Callable[[str, str], dict[str, Any]]


def echo_names(_: str, user: str) -> dict[str, Any]:
    """Respuesta 'bien portada': una frase por ficha usando sólo su nombre."""
    refs = re.findall(r'"id": "(L\d+)", "nombre": "([^"]+)"', user)
    return {
        "explicaciones": [{"id": r, "texto": f"{n} encaja con lo que buscas."} for r, n in refs]
    }


class FakeLLM:
    def __init__(
        self,
        responder: Responder = echo_names,
        *,
        delay_s: float = 0.0,
        error: Exception | None = None,
        model: str = "fake-llm",
    ) -> None:
        self.model = model
        self.calls: list[str] = []
        self._responder = responder
        self._delay = delay_s
        self._error = error

    async def complete_json(
        self, system: str, user: str, *, timeout_s: float, max_tokens: int = 600
    ) -> dict[str, Any]:
        self.calls.append(user)
        if self._delay:
            await asyncio.sleep(self._delay)
        if self._error:
            raise self._error
        return self._responder(system, user)

    async def aclose(self) -> None:
        return None


class FakeCacheRepo:
    def __init__(self) -> None:
        self.rows: dict[str, CachedExplanation] = {}

    async def get_many(self, keys: Sequence[str], ttl_s: int) -> dict[str, CachedExplanation]:
        return {k: self.rows[k] for k in keys if k in self.rows}

    async def put_many(self, items: Sequence[tuple[str, UUID, str, str]]) -> None:
        for key, _, text, model in items:
            self.rows[key] = CachedExplanation(text, model)


class RecordingTelemetry:
    def __init__(self) -> None:
        self.generations: list[dict[str, Any]] = []
        self.searches: list[dict[str, Any]] = []

    def search(self, *, timings_ms: dict[str, float], metadata: dict[str, Any]) -> None:
        self.searches.append({"timings_ms": timings_ms, **metadata})

    def generation(self, **kwargs: Any) -> None:
        self.generations.append(kwargs)


QUOTA_EXCEEDED = LLMError("HTTPStatusError: 429 Too Many Requests")
