"""CLI del pipeline ETL.

python -m app.etl ingest --zone toluca_centro        # Overpass + Wikidata + embeddings
python -m app.etl ingest --all                       # todas las zonas de zones.yaml
python -m app.etl ingest --zone x --from-file d.json  # desde un volcado Overpass local
python -m app.etl seed-demo                          # datos ficticios sin red
python -m app.etl reembed                            # sólo vectoriza pendientes
python -m app.etl zones                              # lista zonas configuradas
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.migrate import migrate
from app.db.pool import create_pool
from app.domain.tiles import tiles_inside
from app.etl.demo import demo_elements
from app.etl.pipeline import reembed_pending, run_ingest
from app.etl.sources.http import make_client
from app.etl.sources.overpass import fetch_elements
from app.etl.sources.wikidata import fetch_enrichment
from app.etl.zones import load_zones
from app.repositories.coverage import CoverageRepository
from app.repositories.places import PlacesRepository
from app.services.embeddings import Embedder, get_embedder

log = logging.getLogger("app.etl")


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m app.etl", description="Pipeline ETL de RumboAI")
    sub = p.add_subparsers(dest="command", required=True)

    ingest = sub.add_parser("ingest", help="Extrae, normaliza, enriquece y vectoriza POIs")
    target = ingest.add_mutually_exclusive_group(required=True)
    target.add_argument("--zone", action="append", help="Clave de zones.yaml (repetible)")
    target.add_argument("--all", action="store_true", help="Todas las zonas")
    ingest.add_argument("--from-file", type=Path, help="JSON de Overpass ya descargado")
    ingest.add_argument("--no-wikidata", action="store_true", help="Omite el enriquecimiento")

    sub.add_parser("seed-demo", help="Carga POIs ficticios de demostración (sin red)")
    sub.add_parser("reembed", help="Vectoriza lugares pendientes (reseñas nuevas, cambios)")
    sub.add_parser("zones", help="Lista las zonas configuradas")
    return p


@dataclass(frozen=True, slots=True)
class EtlContext:
    places: PlacesRepository
    coverage: CoverageRepository
    embedder: Embedder


async def _with_repo(fn: Any) -> Any:
    settings = get_settings()
    migrate(settings.database_url)
    pool = create_pool(settings.database_url, max_size=4)
    await pool.open()
    try:
        return await fn(
            EtlContext(PlacesRepository(pool), CoverageRepository(pool), get_embedder(settings))
        )
    finally:
        await pool.close()


async def _ingest(args: argparse.Namespace) -> list[dict[str, Any]]:
    zones = load_zones()
    keys: Sequence[str] = list(zones) if args.all else args.zone
    unknown = [k for k in keys if k not in zones]
    if unknown:
        raise SystemExit(f"Zonas desconocidas: {unknown}. Disponibles: {list(zones)}")

    async def job(ctx: EtlContext) -> list[dict[str, Any]]:
        results = []
        async with make_client() as client:
            describe = None if args.no_wikidata else partial(fetch_enrichment, client)
            for key in keys:
                # Una zona caída (Overpass saturado) no debe impedir ingerir las demás.
                try:
                    if args.from_file:
                        raw = args.from_file.read_text(encoding="utf-8")
                        elements = json.loads(raw)["elements"]
                    else:
                        elements = await fetch_elements(client, zones[key].bbox)
                    stats = await run_ingest(
                        elements=elements,
                        repo=ctx.places,
                        embedder=ctx.embedder,
                        fetch_enrichment=describe,
                    )
                    bbox = zones[key].bbox
                    tiles = tiles_inside(bbox.south, bbox.west, bbox.north, bbox.east)
                    await ctx.coverage.mark(tiles, stats.inserted + stats.updated)
                    results.append({"zone": key, **stats.as_dict()})
                except RuntimeError as exc:
                    log.error("zone failed", extra={"zone": key, "error": str(exc)})
                    results.append({"zone": key, "error": str(exc)})
        return results

    result: list[dict[str, Any]] = await _with_repo(job)
    return result


async def _seed_demo() -> dict[str, Any]:
    async def job(ctx: EtlContext) -> dict[str, Any]:
        stats = await run_ingest(elements=demo_elements(), repo=ctx.places, embedder=ctx.embedder)
        return stats.as_dict()

    result: dict[str, Any] = await _with_repo(job)
    return result


async def _reembed() -> dict[str, int]:
    async def job(ctx: EtlContext) -> dict[str, int]:
        return {"embedded": await reembed_pending(ctx.places, ctx.embedder)}

    result: dict[str, int] = await _with_repo(job)
    return result


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    configure_logging(get_settings().log_level)
    if args.command == "zones":
        for z in load_zones().values():
            print(f"{z.key:<20} {z.label:<28} {z.bbox}")
        return 0
    runners = {
        "ingest": lambda: _ingest(args),
        "seed-demo": _seed_demo,
        "reembed": _reembed,
    }
    result = asyncio.run(runners[args.command]())
    print(json.dumps(result, ensure_ascii=False, indent=2))
    failed = isinstance(result, list) and any("error" in r for r in result)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
