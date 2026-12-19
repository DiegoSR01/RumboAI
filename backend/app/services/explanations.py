"""Explicabilidad RAG (RF-06) con grounding (RN-05), degradación elegante (RN-06) y caché.

Flujo para el Top-K:
  1. Clave de caché por (versión prompt, modelo, hash de preferencias, consulta, lugar).
  2. Memoria (LRU-TTL) → base de datos → lo que falte va al LLM en **una** llamada.
  3. Timeout duro (3 s por defecto). Error, cuota agotada o timeout ⇒ plantilla.
  4. Cada texto generado pasa por ``check_grounding``; si falla ⇒ plantilla.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from app.core.cache import TTLCache
from app.core.config import Settings
from app.domain.models import ScoredPlace
from app.domain.opening_hours import closes_at, is_open
from app.domain.taxonomy import CATEGORY_LABELS_ES, tag_label_es
from app.llm.client import LLMClient, LLMError
from app.llm.grounding import check_grounding, mentions_other_place
from app.llm.prompts import PROMPT_VERSION, SYSTEM_PROMPT, build_user_prompt
from app.observability.telemetry import Telemetry
from app.repositories.explanations import CachedExplanation, ExplanationCacheRepository
from app.schemas.recommendations import ExplanationOut
from app.services.profile_service import ProfileContext
from app.services.timezones import tz_for

log = logging.getLogger(__name__)

MAX_DESCRIPTION_CHARS = 400


# --------------------------------------------------------------------------- hechos


def place_facts(sp: ScoredPlace, ref: str) -> dict[str, Any]:
    """Ficha compacta y verificable: lo único que el LLM puede afirmar sobre el lugar."""
    p = sp.place
    md = p.metadata
    facts: dict[str, Any] = {
        "id": ref,
        "nombre": p.name,
        "tipo": CATEGORY_LABELS_ES.get(p.category, p.category),
        "distancia": format_distance(p.distance_m),
        "caracteristicas": sorted(tag_label_es(t) for t in p.tags if not t.startswith("category:")),
        "coincide_con_usuario": [tag_label_es(t) for t in sp.matched_tags],
    }
    optional = {
        "direccion": p.address,
        "horario_osm": md.get("opening_hours"),
        "descripcion": (p.description or "")[:MAX_DESCRIPTION_CHARS],
        "valoracion": f"{p.avg_rating:.1f}/5 ({p.rating_count} reseñas)"
        if p.rating_count
        else None,
    }
    facts.update({k: v for k, v in optional.items() if v})
    return facts


def format_distance(meters: float) -> str:
    """Distancia redondeada (100 m / 0.1 km): legible y estable para la caché."""
    return (
        f"{max(100, round(meters / 100) * 100):.0f} m"
        if meters < 950
        else f"{meters / 1000:.1f} km"
    )


def _first_sentence(text: str | None, limit: int = 120) -> str | None:
    if not text:
        return None
    sentence = text.strip().split("\n")[0].split(". ")[0].rstrip(".")
    return sentence + "." if 15 <= len(sentence) <= limit else None


def template_explanation(sp: ScoredPlace, now: datetime | None = None) -> str:
    """Explicación de respaldo (RN-06): sólo hechos del motor y de la ficha, sin generación."""
    p = sp.place
    label = CATEGORY_LABELS_ES.get(p.category, p.category)
    matched = [tag_label_es(t) for t in sp.matched_tags if not t.startswith("category:")]
    others = sorted(
        tag_label_es(t)
        for t in p.tags
        if not t.startswith("category:") and t not in sp.matched_tags
    )

    if matched:
        lead = "Encaja con lo que buscas: " + ", ".join(matched[:4]) + "."
    else:
        lead = _first_sentence(p.description) or (
            "Destaca por: " + ", ".join(others[:3]) + "." if others else ""
        )

    facts = [f"{label.capitalize()} a {format_distance(p.distance_m)}"]
    local_now = now or datetime.now(tz_for(p.lat, p.lon, "UTC"))
    hours = p.metadata.get("opening_hours")
    if is_open(hours, local_now):
        closing = closes_at(hours, local_now)
        facts.append(f"abierto hasta las {closing}" if closing else "abierto ahora")
    if p.rating_count:
        facts.append(f"{p.avg_rating:.1f}★ de {p.rating_count} reseña(s)")
    return " ".join(x for x in (lead, ", ".join(facts) + ".") if x)


# --------------------------------------------------------------------------- servicio


class ExplanationService:
    def __init__(
        self,
        llm: LLMClient | None,
        cache_repo: ExplanationCacheRepository,
        telemetry: Telemetry,
        settings: Settings,
    ) -> None:
        self._llm = llm
        self._repo = cache_repo
        self._telemetry = telemetry
        self._timeout = settings.llm_timeout_s
        self._ttl = settings.explanation_cache_ttl_s
        self._memory: TTLCache[CachedExplanation] = TTLCache(
            2_000, settings.explanation_cache_ttl_s
        )

    async def explain(
        self, items: Sequence[ScoredPlace], query: str | None, profile: ProfileContext
    ) -> dict[UUID, ExplanationOut]:
        if not items:
            return {}
        if self._llm is None:
            return {sp.place.id: self._template(sp) for sp in items}

        model = self._llm.model
        keys = {sp.place.id: self._cache_key(model, profile, query, sp) for sp in items}
        result: dict[UUID, ExplanationOut] = {}

        cached = await self._lookup(list(keys.values()))
        pending = []
        for sp in items:
            hit = cached.get(keys[sp.place.id])
            if hit:
                result[sp.place.id] = ExplanationOut(text=hit.text, source="cache", model=hit.model)
            else:
                pending.append(sp)

        if pending:
            generated = await self._generate(pending, query, profile)
            to_store = []
            for sp in pending:
                text = generated.get(sp.place.id)
                if text is None:
                    result[sp.place.id] = self._template(sp)
                    continue
                result[sp.place.id] = ExplanationOut(text=text, source="llm", model=model)
                to_store.append((keys[sp.place.id], sp.place.id, text, model))
            await self._store(to_store)
        return result

    # ------------------------------------------------------------------ internos

    async def _generate(
        self, items: Sequence[ScoredPlace], query: str | None, profile: ProfileContext
    ) -> dict[UUID, str]:
        """Una llamada para todo el lote. Devuelve sólo los textos que pasan el grounding."""
        assert self._llm is not None
        refs = {f"L{i + 1}": sp for i, sp in enumerate(items)}
        facts = {ref: place_facts(sp, ref) for ref, sp in refs.items()}
        prompt = build_user_prompt(list(facts.values()), profile.summary, query)

        start = datetime.now(UTC)
        error: str | None = None
        raw: dict[str, Any] = {}
        try:
            raw = await asyncio.wait_for(
                self._llm.complete_json(SYSTEM_PROMPT, prompt, timeout_s=self._timeout),
                timeout=self._timeout,
            )
        except (LLMError, TimeoutError) as exc:
            error = f"{type(exc).__name__}: {exc}"
            log.warning("llm fallback to templates", extra={"error": error})

        accepted: dict[UUID, str] = {}
        rejected: dict[str, str] = {}
        names = [sp.place.name for sp in items]
        for entry in _entries(raw):
            ref, text = str(entry.get("id", "")), str(entry.get("texto", "")).strip()
            sp = refs.get(ref)
            if sp is None:
                continue
            verdict = check_grounding(text, json.dumps(facts[ref], ensure_ascii=False))
            if not verdict.ok:
                rejected[ref] = verdict.reason or "unknown"
            elif mentions_other_place(text, sp.place.name, names):
                rejected[ref] = "cross_contamination"
            else:
                accepted[sp.place.id] = text

        self._telemetry.generation(
            name="explanations",
            model=self._llm.model,
            prompt=prompt,
            output=raw,
            start=start,
            end=datetime.now(UTC),
            metadata={
                "prompt_version": PROMPT_VERSION,
                "requested": len(items),
                "accepted": len(accepted),
                "rejected": rejected,
            },
            error=error,
        )
        return accepted

    async def _lookup(self, keys: list[str]) -> dict[str, CachedExplanation]:
        found = {k: v for k in keys if (v := self._memory.get(k)) is not None}
        missing = [k for k in keys if k not in found]
        if missing:
            from_db = await self._repo.get_many(missing, self._ttl)
            for k, v in from_db.items():
                self._memory.set(k, v)
            found.update(from_db)
        return found

    async def _store(self, items: list[tuple[str, UUID, str, str]]) -> None:
        for key, _, text, model in items:
            self._memory.set(key, CachedExplanation(text, model))
        try:
            await self._repo.put_many(items)
        except Exception:
            log.warning("explanation cache write failed", exc_info=True)

    @staticmethod
    def _template(sp: ScoredPlace) -> ExplanationOut:
        return ExplanationOut(text=template_explanation(sp), source="template", model=None)

    @staticmethod
    def _cache_key(model: str, profile: ProfileContext, query: str | None, sp: ScoredPlace) -> str:
        pref_hash = (
            "|".join(sorted(profile.wanted_tags)) + f"|{profile.budget_level}|{profile.summary}"
        )
        # La distancia formateada forma parte de la ficha: misma ficha ⇒ mismo texto válido.
        distance = format_distance(sp.place.distance_m)
        raw = "\x1f".join(
            [PROMPT_VERSION, model, pref_hash, (query or "").lower(), str(sp.place.id), distance]
        )
        return hashlib.sha256(raw.encode()).hexdigest()


def _entries(raw: dict[str, Any]) -> list[dict[str, Any]]:
    entries = raw.get("explicaciones") or raw.get("explanations") or []
    return [e for e in entries if isinstance(e, dict)] if isinstance(entries, list) else []
