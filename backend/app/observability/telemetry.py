"""Telemetría RAG: latencia de búsqueda vs. generación, tokens y calidad (grounding).

``Telemetry`` es un puerto; ``LangfuseTelemetry`` el adaptador para Langfuse Cloud (free tier).
Sin credenciales se usa ``LogTelemetry`` (logs JSON estructurados), de modo que la
observabilidad nunca es un requisito para arrancar y nunca bloquea una petición.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Protocol

from app.core.config import Settings

log = logging.getLogger("app.telemetry")


class Telemetry(Protocol):
    def search(self, *, timings_ms: dict[str, float], metadata: dict[str, Any]) -> None: ...

    def generation(
        self,
        *,
        name: str,
        model: str,
        prompt: str,
        output: Any,
        start: datetime,
        end: datetime,
        metadata: dict[str, Any],
        error: str | None = None,
    ) -> None: ...


class LogTelemetry:
    def search(self, *, timings_ms: dict[str, float], metadata: dict[str, Any]) -> None:
        log.info("search", extra={"timings_ms": timings_ms, **metadata})

    def generation(
        self,
        *,
        name: str,
        model: str,
        prompt: str,
        output: Any,
        start: datetime,
        end: datetime,
        metadata: dict[str, Any],
        error: str | None = None,
    ) -> None:
        log.info(
            "generation",
            extra={
                "name": name,
                "model": model,
                "latency_ms": round((end - start).total_seconds() * 1000, 1),
                "error": error,
                **metadata,
            },
        )


class LangfuseTelemetry(LogTelemetry):
    """Envía trazas a Langfuse además de registrarlas en logs. Fallos ⇒ se ignoran."""

    def __init__(self, public_key: str, secret_key: str, host: str) -> None:
        from langfuse import Langfuse  # dependencia opcional (extra "observability")

        self._lf = Langfuse(public_key=public_key, secret_key=secret_key, host=host)

    def search(self, *, timings_ms: dict[str, float], metadata: dict[str, Any]) -> None:
        super().search(timings_ms=timings_ms, metadata=metadata)
        try:
            self._lf.trace(name="recommendation", metadata={"timings_ms": timings_ms, **metadata})
        except Exception:
            log.warning("langfuse search trace failed", exc_info=True)

    def generation(
        self,
        *,
        name: str,
        model: str,
        prompt: str,
        output: Any,
        start: datetime,
        end: datetime,
        metadata: dict[str, Any],
        error: str | None = None,
    ) -> None:
        super().generation(
            name=name, model=model, prompt=prompt, output=output, start=start, end=end,
            metadata=metadata, error=error,
        )  # fmt: skip
        try:
            self._lf.trace(name=name, metadata=metadata).generation(
                name=name,
                model=model,
                input=prompt,
                output=output,
                start_time=start,
                end_time=end,
                metadata=metadata,
                level="ERROR" if error else "DEFAULT",
                status_message=error,
            )
        except Exception:
            log.warning("langfuse generation trace failed", exc_info=True)


def build_telemetry(settings: Settings) -> Telemetry:
    if settings.langfuse_public_key and settings.langfuse_secret_key:
        try:
            return LangfuseTelemetry(
                settings.langfuse_public_key, settings.langfuse_secret_key, settings.langfuse_host
            )
        except ImportError:
            log.warning("langfuse no instalado; usando telemetría por logs")
    return LogTelemetry()
