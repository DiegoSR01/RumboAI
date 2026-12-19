"""Cliente HTTP compartido por las fuentes del ETL: User-Agent identificable y reintentos."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

log = logging.getLogger(__name__)

USER_AGENT = "RumboAI-ETL/0.1 (+https://github.com/DiegoSR01/RumboAI)"
RETRYABLE_STATUS = {429, 502, 503, 504}


def make_client(**kwargs: Any) -> httpx.AsyncClient:
    """Cliente con User-Agent propio y salida por IPv4.

    Algunos hosts (p. ej. Render) anuncian IPv6 pero no lo enrutan: Overpass y Photon
    fallaban con "All connection attempts failed" aunque respondían desde un navegador.
    """
    kwargs.setdefault("timeout", httpx.Timeout(90.0, connect=10.0))
    kwargs.setdefault(
        "transport",
        httpx.AsyncHTTPTransport(local_address="0.0.0.0", retries=1),  # noqa: S104 (origen, no escucha)
    )
    headers = {"User-Agent": USER_AGENT, **kwargs.pop("headers", {})}
    return httpx.AsyncClient(headers=headers, follow_redirects=True, **kwargs)


async def request_with_retry(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    *,
    attempts: int = 4,
    backoff_s: float = 2.0,
    **kwargs: Any,
) -> httpx.Response:
    """Backoff exponencial ante errores de red y respuestas 429/5xx transitorias."""
    for attempt in range(1, attempts + 1):
        try:
            resp = await client.request(method, url, **kwargs)
            if resp.status_code not in RETRYABLE_STATUS:
                resp.raise_for_status()
                return resp
            reason = f"HTTP {resp.status_code}"
        except httpx.TransportError as exc:
            reason = type(exc).__name__
        if attempt == attempts:
            raise httpx.HTTPError(f"{method} {url} falló tras {attempts} intentos: {reason}")
        delay = backoff_s * 2 ** (attempt - 1)
        log.warning("retrying request", extra={"url": url, "reason": reason, "delay_s": delay})
        await asyncio.sleep(delay)
    raise AssertionError("unreachable")
