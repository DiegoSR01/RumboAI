"""Enriquecimiento desde Wikidata / Wikipedia (museos, monumentos, sitios culturales).

1. ``wbgetentities`` en lotes de 50 QIDs → descripción corta, título de Wikipedia e imagen (P18).
2. Wikipedia REST ``page/summary`` → extracto (prioriza español, luego inglés) y miniatura.
"""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from urllib.parse import quote

import httpx

from app.etl.sources.http import request_with_retry

log = logging.getLogger(__name__)

WIKIDATA_API = "https://www.wikidata.org/w/api.php"
WIKIPEDIA_SUMMARY = "https://{lang}.wikipedia.org/api/rest_v1/page/summary/{title}"
BATCH = 50
MAX_EXTRACT_CHARS = 1200
COMMONS_FILE = "https://commons.wikimedia.org/wiki/Special:FilePath/{name}?width=800"
_QID = re.compile(r"^Q\d+$")


@dataclass(frozen=True, slots=True)
class Enrichment:
    description: str | None = None
    image: str | None = None


async def fetch_enrichment(
    client: httpx.AsyncClient,
    qids: Iterable[str],
    languages: Sequence[str] = ("es", "en"),
    concurrency: int = 4,
) -> dict[str, Enrichment]:
    """Devuelve ``{qid: Enrichment}`` sólo para los QIDs con información útil."""
    valid = sorted({q for q in qids if _QID.match(q)})
    entities: dict[str, dict] = {}
    for i in range(0, len(valid), BATCH):
        entities.update(await _get_entities(client, valid[i : i + BATCH], languages))

    sem = asyncio.Semaphore(concurrency)

    async def resolve(qid: str, entity: dict) -> tuple[str, Enrichment]:
        async with sem:
            return qid, await _describe_entity(client, entity, languages)

    results = await asyncio.gather(*(resolve(q, e) for q, e in entities.items()))
    out = {qid: e for qid, e in results if e.description or e.image}
    log.info("wikidata enriched", extra={"requested": len(valid), "enriched": len(out)})
    return out


async def _get_entities(
    client: httpx.AsyncClient, qids: Sequence[str], languages: Sequence[str]
) -> dict[str, dict]:
    params = {
        "action": "wbgetentities",
        "ids": "|".join(qids),
        "props": "descriptions|sitelinks|claims",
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
) -> Enrichment:
    image = _p18_image(entity)
    sitelinks = entity.get("sitelinks", {})
    for lang in languages:
        link = sitelinks.get(f"{lang}wiki")
        if link:
            extract, thumb = await _wikipedia_summary(client, lang, link["title"])
            if extract:
                return Enrichment(extract, image or thumb)
    for lang in languages:
        desc = entity.get("descriptions", {}).get(lang, {}).get("value")
        if desc:
            return Enrichment(desc, image)
    return Enrichment(None, image)


def _p18_image(entity: dict) -> str | None:
    try:
        name = entity["claims"]["P18"][0]["mainsnak"]["datavalue"]["value"]
    except (KeyError, IndexError, TypeError):
        return None
    return COMMONS_FILE.format(name=quote(str(name).replace(" ", "_"), safe=""))


async def _wikipedia_summary(
    client: httpx.AsyncClient, lang: str, title: str
) -> tuple[str | None, str | None]:
    url = WIKIPEDIA_SUMMARY.format(lang=lang, title=quote(title.replace(" ", "_"), safe=""))
    try:
        resp = await request_with_retry(client, "GET", url, attempts=2)
    except httpx.HTTPError:
        return None, None
    data = resp.json()
    extract = (data.get("extract") or "").strip()[:MAX_EXTRACT_CHARS] or None
    thumb = (data.get("thumbnail") or {}).get("source")
    return extract, thumb
