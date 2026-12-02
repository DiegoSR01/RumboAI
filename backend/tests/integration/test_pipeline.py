from __future__ import annotations

import pytest

from app.db.pool import DbPool
from app.etl.demo import demo_elements
from app.etl.pipeline import reembed_pending, run_ingest
from app.repositories.places import PlacesRepository
from app.services.embeddings import HashingEmbedder

pytestmark = pytest.mark.integration


async def test_demo_ingest_is_idempotent(clean_db: DbPool, embedder: HashingEmbedder) -> None:
    repo = PlacesRepository(clean_db)
    elements = demo_elements()

    first = await run_ingest(elements=elements, repo=repo, embedder=embedder)
    assert first.after_batch_dedup == len(elements) - 1  # el museo duplicado se fusiona (RN-07)
    assert first.inserted == first.after_batch_dedup
    assert first.embedded == first.inserted

    second = await run_ingest(elements=elements, repo=repo, embedder=embedder)
    assert second.inserted == 0
    assert second.updated == first.inserted
    assert second.embedded == 0  # contenido idéntico ⇒ sin re-embedding
    assert await repo.count() == first.inserted


async def test_changed_content_triggers_reembed(
    clean_db: DbPool, embedder: HashingEmbedder
) -> None:
    repo = PlacesRepository(clean_db)
    elements = demo_elements()
    await run_ingest(elements=elements, repo=repo, embedder=embedder)

    elements[0]["tags"]["description"] = "Nueva descripción con terraza"
    stats = await run_ingest(elements=elements, repo=repo, embedder=embedder)
    assert stats.embedded == 1


async def test_cross_source_duplicate_is_skipped(
    clean_db: DbPool, embedder: HashingEmbedder
) -> None:
    repo = PlacesRepository(clean_db)
    await run_ingest(elements=demo_elements(), repo=repo, embedder=embedder)
    cafe = next(e for e in demo_elements() if e["tags"]["name"] == "Café Nevado")
    twin = {
        "type": "way",
        "id": 123,
        "center": {"lat": cafe["lat"] + 0.0001, "lon": cafe["lon"]},
        "tags": {"name": "Cafe Nevado", "amenity": "cafe"},
    }
    stats = await run_ingest(elements=[twin], repo=repo, embedder=embedder)
    assert stats.skipped_existing_duplicates == 1 and stats.inserted == 0


async def test_reembed_nothing_pending(clean_db: DbPool, embedder: HashingEmbedder) -> None:
    assert await reembed_pending(PlacesRepository(clean_db), embedder) == 0
