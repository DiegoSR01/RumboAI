"""Enriquecimiento textual desde Wikidata / Wikipedia (museos, monumentos, sitios culturales).

1. ``wbgetentities`` en lotes de 50 QIDs → descripción corta y título de Wikipedia.
2. Wikipedia REST ``page/summary`` → extracto (prioriza español, luego inglés).
"""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Iterable, Sequence
from urllib.parse import quote

import httpx

from app.etl.sources.http import request_with_retry

log = logging.getLogger(__name__)

WIKIDATA_API = "https://www.wikidata.org/w/api.php"
WIKIPEDIA_SUMMARY = "https://{lang}.wikipedia.org/api/rest_v1/page/summary/{title}"
BATCH = 50
MAX_EXTRACT_CHARS = 1200
_QID = re.compile(r"^Q\d+$")


async def fetch_descriptions(
    client: httpx.AsyncClient,
    qids: Iterable[str],
    languages: Sequence[str] = ("es", "en"),
    concurrency: int = 4,
) -> dict[str, str]:
    """Devuelve ``{qid: texto}`` sólo para los QIDs con información útil."""
    valid = sorted({q for q in qids if _QID.match(q)})
    entities: dict[str, dict] = {}
    for i in range(0, len(valid), BATCH):
        entities.update(await _get_entities(client, valid[i : i + BATCH], languages))

    sem = asyncio.Semaphore(concurrency)

    async def resolve(qid: str, entity: dict) -> tuple[str, str | None]:
        async with sem:
            return qid, await _describe_entity(client, entity, languages)

    results = await asyncio.gather(*(resolve(q, e) for q, e in entities.items()))
    out = {qid: text for qid, text in results if text}
    log.info("wikidata enriched", extra={"requested": len(valid), "enriched": len(out)})
    return out


async def _get_entities(
    client: httpx.AsyncClient, qids: Sequence[str], languages: Sequence[str]
) -> dict[str, dict]:
    params = {
        "action": "wbgetentities",
        "ids": "|".join(qids),
        "props": "descriptions|sitelinks",
        "languages": "|".join(languages),
        "sitefilter": "|".join(f"{lang}wiki" for lang in languages),
        "format": "json",
    }
    try:
        resp = await request_with_retry(client, "GET", WIKIDATA_API, params=params)
    except httpx.HTTPError as exc:  # el enriquecimiento nunca debe tumbar la ingesta
        log.warning("wikidata batch failed", extra={"error": str(exc)})
        return {}
    return {k: v for k, v in resp.json().get("entities", {}).items() if "missing" not in v}


async def _describe_entity(
    client: httpx.AsyncClient, entity: dict, languages: Sequence[str]
) -> str | None:
    sitelinks = entity.get("sitelinks", {})
    for lang in languages:
        link = sitelinks.get(f"{lang}wiki")
        if link:
            extract = await _wikipedia_extract(client, lang, link["title"])
            if extract:
                return extract
    for lang in languages:
        desc = entity.get("descriptions", {}).get(lang, {}).get("value")
        if desc:
            return desc
    return None


async def _wikipedia_extract(client: httpx.AsyncClient, lang: str, title: str) -> str | None:
    url = WIKIPEDIA_SUMMARY.format(lang=lang, title=quote(title.replace(" ", "_"), safe=""))
    try:
        resp = await request_with_retry(client, "GET", url, attempts=2)
    except httpx.HTTPError:
        return None
    extract = (resp.json().get("extract") or "").strip()
    return extract[:MAX_EXTRACT_CHARS] or None
