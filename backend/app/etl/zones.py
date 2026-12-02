"""Carga del catálogo de zonas de ingesta (``zones.yaml``)."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from app.etl.sources.overpass import BBox

ZONES_FILE = Path(__file__).with_name("zones.yaml")


@dataclass(frozen=True, slots=True)
class Zone:
    key: str
    label: str
    bbox: BBox


@lru_cache
def load_zones(path: Path = ZONES_FILE) -> dict[str, Zone]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))["zones"]
    return {k: Zone(key=k, label=v["label"], bbox=BBox(*v["bbox"])) for k, v in raw.items()}
