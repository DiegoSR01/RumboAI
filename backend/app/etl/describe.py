"""Perfiles descriptivos sintéticos estructurados.

Garantizan que **todo** lugar tenga texto denso para vectorizar aunque OSM sólo aporte
etiquetas. El texto se genera exclusivamente a partir de datos reales del lugar
(nunca se inventan atributos), en español, y es también la base de *grounding* del RAG.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from app.domain.taxonomy import CATEGORY_LABELS_ES, split_tag, tag_label_es

MAX_REVIEWS_IN_DOCUMENT = 5


def synthetic_summary(
    *,
    name: str,
    category: str,
    tags: Iterable[str],
    metadata: Mapping[str, Any],
    address: str | None = None,
) -> str:
    """Frase descriptiva legible construida sólo con hechos presentes."""
    label = CATEGORY_LABELS_ES.get(category, category)
    by_group: dict[str, list[str]] = {}
    for t in sorted(tags):
        group, _ = split_tag(t)
        if group != "category":
            by_group.setdefault(group, []).append(tag_label_es(t))

    sentences = [
        f"{name} es un(a) {label}" + (f" ubicado(a) en {address}" if address else "") + "."
    ]
    if by_group.get("cuisine"):
        sentences.append(f"Cocina: {', '.join(by_group['cuisine'])}.")
    if by_group.get("diet"):
        sentences.append(f"Ofrece {', '.join(by_group['diet'])}.")
    if by_group.get("amenity"):
        sentences.append(f"Servicios: {', '.join(by_group['amenity'])}.")
    if by_group.get("interest"):
        sentences.append(f"Ideal para: {', '.join(by_group['interest'])}.")
    if metadata.get("opening_hours"):
        sentences.append(f"Horario (OSM): {metadata['opening_hours']}.")
    return " ".join(sentences)


def build_document(
    *,
    name: str,
    category: str,
    tags: Iterable[str],
    metadata: Mapping[str, Any],
    description: str | None = None,
    address: str | None = None,
    reviews: Sequence[str] = (),
) -> str:
    """Texto que se vectoriza: resumen sintético + descripción enciclopédica + reseñas."""
    parts = [
        synthetic_summary(
            name=name, category=category, tags=tags, metadata=metadata, address=address
        )
    ]
    if description:
        parts.append(description.strip())
    if metadata.get("description") and metadata["description"] != description:
        parts.append(str(metadata["description"]).strip())
    if reviews:
        joined = " | ".join(r.strip() for r in reviews[:MAX_REVIEWS_IN_DOCUMENT] if r.strip())
        if joined:
            parts.append(f"Opiniones de visitantes: {joined}")
    return "\n".join(parts)


def content_hash(document: str) -> str:
    return hashlib.sha256(document.encode("utf-8")).hexdigest()
