"""Cliente LLM único para APIs compatibles con OpenAI Chat Completions.

Groq (``https://api.groq.com/openai/v1``) y Ollama (``http://localhost:11434/v1``) exponen el
mismo contrato, así que un solo cliente cubre producción y desarrollo local (DRY).
Se pide salida JSON (``response_format=json_object``) para obtener respuestas estructuradas
que luego valida Pydantic.
"""

from __future__ import annotations

import json
from typing import Any, Protocol

import httpx

from app.core.config import Settings


class LLMError(RuntimeError):
    """Cualquier fallo del proveedor: red, cuota (429), timeout o JSON inválido."""


class LLMClient(Protocol):
    model: str

    async def complete_json(
        self, system: str, user: str, *, timeout_s: float, max_tokens: int = 600
    ) -> dict[str, Any]: ...


class OpenAICompatibleClient:
    def __init__(self, base_url: str, model: str, api_key: str | None = None) -> None:
        self.model = model
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._http = httpx.AsyncClient(base_url=base_url.rstrip("/"), headers=headers)

    async def complete_json(
        self, system: str, user: str, *, timeout_s: float, max_tokens: int = 600
    ) -> dict[str, Any]:
        payload = {
            "model": self.model,
            "temperature": 0.2,  # baja creatividad: favorece el grounding
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        try:
            resp = await self._http.post("/chat/completions", json=payload, timeout=timeout_s)
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            parsed = json.loads(content)
        except (httpx.HTTPError, KeyError, IndexError, json.JSONDecodeError) as exc:
            raise LLMError(f"{type(exc).__name__}: {exc}") from exc
        if not isinstance(parsed, dict):
            raise LLMError("La respuesta no es un objeto JSON")
        return parsed

    async def aclose(self) -> None:
        await self._http.aclose()


def build_llm(settings: Settings) -> OpenAICompatibleClient | None:
    """Groq si hay API key; Ollama local si se elige; ``None`` ⇒ sólo plantillas (RN-06)."""
    if settings.llm_provider == "groq" and settings.groq_api_key:
        return OpenAICompatibleClient(
            settings.groq_base_url, settings.groq_model, settings.groq_api_key
        )
    if settings.llm_provider == "ollama":
        return OpenAICompatibleClient(f"{settings.ollama_base_url}/v1", settings.ollama_model)
    return None
