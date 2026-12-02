"""Sanitización de texto libre (RNF-03): consultas de búsqueda y reseñas.

Defensa en profundidad contra *prompt injection*:
1. Normalización Unicode y eliminación de caracteres de control / invisibles.
2. Recorte de longitud.
3. Neutralización de patrones típicos de inyección ("ignora las instrucciones…",
   delimitadores de rol, bloques de código) — se reemplazan, no se rechaza la petición.
4. En el prompt, el texto del usuario siempre va dentro de un bloque delimitado y el
   *system prompt* indica tratarlo como datos (ver ``app.llm.prompts``).
"""

from __future__ import annotations

import re
import unicodedata

_CONTROL = re.compile(r"[\u0000-\u0008\u000b-\u001f\u007f-\u009f​-‏ -‮⁠-⁤﻿]")
_WHITESPACE = re.compile(r"\s+")
_INJECTION_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\b(ignore|disregard|forget)\b.{0,30}\b(previous|above|prior|all)\b.{0,30}\b(instructions?|prompts?|rules?)\b",
        r"\b(ignora|olvida|omite)\b.{0,30}\b(las|todas|anteriores|previas)\b.{0,30}\b(instrucciones|reglas|indicaciones)\b",
        r"\b(system|assistant|developer)\s*(prompt|message)?\s*:",
        r"\b(act[uú]a|act|pretend|finge)\s+(como|as)\b",
        r"</?\s*(system|assistant|user|context|instructions?)\s*>",
        r"```",
    )
]
REDACTED = "[…]"


def clean_text(text: str, max_chars: int) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = _CONTROL.sub("", text)
    text = _WHITESPACE.sub(" ", text).strip()
    return text[:max_chars]


def neutralize_injection(text: str) -> tuple[str, bool]:
    flagged = False
    for pattern in _INJECTION_PATTERNS:
        text, n = pattern.subn(REDACTED, text)
        flagged |= n > 0
    return text, flagged


def sanitize_user_text(text: str | None, max_chars: int) -> str | None:
    """Devuelve texto seguro para embeddings y prompts, o ``None`` si queda vacío."""
    if text is None:
        return None
    cleaned, _ = neutralize_injection(clean_text(text, max_chars))
    return cleaned or None
