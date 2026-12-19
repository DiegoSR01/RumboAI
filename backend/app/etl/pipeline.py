"""Orquestación del pipeline ETL (RF-09).

    extraer (Overpass) → normalizar → deduplicar lote (RN-07) → enriquecer (Wikidata)
    → deduplicar contra la base (RN-07) → UPSERT idempotente → vectorizar pendientes

Cada etapa es una función pequeña y testeable; ``run_ingest`` sólo las encadena.
El re-embedding es incremental: sólo se vectorizan lugares cuyo contenido cambió
(``content_hash``) o que recibieron reseñas nuevas (``needs_reembed``).
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import Any

from app.domain.dedup import MAX_DISTANCE_M, deduplicate, name_similarity
from app.domain.dedup import NAME_SIMILARITY_THRESHOLD as NAME_THRESHOLD
from app.domain.models import PlaceRecord
from app.etl.describe import build_document, content_hash
from app.etl.normalize import normalize_elements
from app.etl.sources.wikidata import Enrichment
from app.repositories.places import PlacesRepository
from app.services.embeddings import Embedder

log = logging.getLogger(__name__)

DescriptionFetcher = Callable[[Sequence[str]], Awaitable[Mapping[str, Enrichment]]]


@dataclass
class IngestStats:
    fetched: int = 0
    normalized: int = 0
    after_batch_dedup: int = 0
    with_description: int = 0
    skipped_existing_duplicates: int = 0
    inserted: int = 0
    updated: int = 0
    embedded: int = 0
    seconds: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def richer(a: PlaceRecord, b: PlaceRecord) -> PlaceRecord:
    """Entre dos duplicados conserva el de ficha más completa (más etiquetas y metadatos)."""
    return a if (len(a.tags) + len(a.metadata)) >= (len(b.tags) + len(b.metadata)) else b


def document_for(rec: PlaceRecord) -> str:
    return build_document(
        name=rec.name,
        category=rec.category,
        tags=rec.tags,
        metadata=rec.metadata,
        description=rec.description,
        address=rec.address,
    )


async def enrich(records: list[PlaceRecord], fetch: DescriptionFetcher | None) -> list[PlaceRecord]:
    qids = [r.wikidata for r in records if r.wikidata]
    if fetch is None or not qids:
        return records
    found = await fetch(qids)
    return [r.enriched(found.get(r.wikidata or "")) for r in records]


async def drop_existing_duplicates(
    repo: PlacesRepository, records: list[PlaceRecord]
) -> tuple[list[PlaceRecord], int]:
    """Descarta registros que ya existen en la base bajo otro ``osm_id`` (p. ej. nodo vs way)."""
    neighbors = await repo.existing_neighbors(records, MAX_DISTANCE_M)
    kept: list[PlaceRecord] = []
    for rec in records:
        if any(
            name_similarity(rec.name, n[1]) > NAME_THRESHOLD for n in neighbors.get(rec.osm_id, ())
        ):
            continue
        kept.append(rec)
    return kept, len(records) - len(kept)


async def reembed_pending(
    repo: PlacesRepository, embedder: Embedder, *, batch_size: int = 256
) -> int:
    """Vectoriza en lotes todos los lugares marcados con ``needs_reembed``."""
    total = 0
    while rows := await repo.pending_reembed(batch_size):
        docs = [
            build_document(
                name=r.name,
                category=r.category,
                tags=r.tags,
                metadata=r.metadata,
                description=r.description,
                address=r.address,
                reviews=r.reviews,
            )
            for r in rows
        ]
        vectors = await asyncio.to_thread(embedder.embed_documents, docs)
        await repo.set_embeddings([(r.id, v) for r, v in zip(rows, vectors, strict=True)])
        total += len(rows)
        log.info("embedded batch", extra={"batch": len(rows), "total": total})
    return total


async def run_ingest(
    *,
    elements: Sequence[Mapping[str, Any]],
    repo: PlacesRepository,
    embedder: Embedder,
    fetch_enrichment: DescriptionFetcher | None = None,
) -> IngestStats:
    started = time.perf_counter()
    stats = IngestStats(fetched=len(elements))

    records = normalize_elements(elements)
    stats.normalized = len(records)

    records = deduplicate(records, prefer=richer)
    stats.after_batch_dedup = len(records)

    records = await enrich(records, fetch_enrichment)
    stats.with_description = sum(1 for r in records if r.description)

    records, stats.skipped_existing_duplicates = await drop_existing_duplicates(repo, records)

    upsert = await repo.upsert([(r, content_hash(document_for(r))) for r in records])
    stats.inserted, stats.updated = upsert.inserted, upsert.updated

    stats.embedded = await reembed_pending(repo, embedder)
    stats.seconds = round(time.perf_counter() - started, 2)
    log.info("ingest finished", extra=stats.as_dict())
    return stats
