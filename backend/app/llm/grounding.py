"""RN-05 · Verificación de *grounding* de las explicaciones generadas.

El LLM recibe la instrucción de no inventar, pero la instrucción no es una garantía.
Esta capa determinista rechaza cualquier explicación que mencione:

* números (precios, horarios, distancias, años, calificaciones) ausentes de la ficha,
* referencias monetarias si la ficha no tiene información de precios,
* longitudes fuera de límite o texto vacío.

Una explicación rechazada se sustituye por la plantilla (RN-06): preferimos una frase
sobria y cierta a una atractiva e inventada.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from app.llm.prompts import MAX_EXPLANATION_CHARS

_NUMBER = re.compile(r"\d+(?:[.,:]\d+)*")
_MONEY = re.compile(
    r"(\$|\bmxn\b|\bpesos?\b|\bd[oó]lares?\b|\bprecio|\bbarat|\bcar[oa]s?\b|\beconómic)",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class GroundingResult:
    ok: bool
    reason: str | None = None


def _fold(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def check_grounding(text: str, facts_blob: str) -> GroundingResult:
    """``facts_blob`` es la ficha serializada que recibió el modelo para ese lugar."""
    stripped = text.strip()
    if not stripped:
        return GroundingResult(False, "empty")
    if len(stripped) > MAX_EXPLANATION_CHARS + 40:  # pequeña tolerancia
        return GroundingResult(False, "too_long")

    facts_digits = {n.replace(",", ".") for n in _NUMBER.findall(facts_blob)}
    for num in _NUMBER.findall(stripped):
        if num.replace(",", ".") not in facts_digits:
            return GroundingResult(False, f"ungrounded_number:{num}")

    if _MONEY.search(stripped) and not _MONEY.search(facts_blob):
        return GroundingResult(False, "ungrounded_price")
    return GroundingResult(True)


def mentions_other_place(text: str, own_name: str, other_names: list[str]) -> bool:
    """Detecta contaminación cruzada entre fichas (el texto de L1 habla de L2)."""
    folded = _fold(text)
    return any(_fold(n) in folded for n in other_names if n and _fold(n) not in _fold(own_name))
