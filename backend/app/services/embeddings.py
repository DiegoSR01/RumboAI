"""Proveedores de embeddings intercambiables (ADR-004).

* ``SentenceTransformerEmbedder`` — producción. Por defecto ``intfloat/multilingual-e5-small``
  (384 d, español + inglés, CPU). Los modelos E5 requieren prefijos ``query:`` / ``passage:``.
* ``HashingEmbedder`` — determinista y sin dependencias (n-gramas de caracteres y palabras
  proyectados con hashing firmado). Ideal para CI, tests y desarrollo sin red; captura
  solapamiento léxico, no sinónimos.

Ambos devuelven vectores L2-normalizados de ``dim`` dimensiones, por lo que la similitud
coseno es directamente el producto punto y es compatible con ``vector_cosine_ops``.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections.abc import Sequence
from functools import lru_cache
from typing import TYPE_CHECKING, Any, Protocol

import numpy as np

from app.domain.vectors import Vector, normalize

if TYPE_CHECKING:
    from app.core.config import Settings


class Embedder(Protocol):
    dim: int
    model_name: str

    def embed_documents(self, texts: Sequence[str]) -> list[Vector]: ...
    def embed_query(self, text: str) -> Vector: ...


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str, dim: int, batch_size: int = 32) -> None:
        from sentence_transformers import SentenceTransformer  # import perezoso: torch es pesado

        self.model_name = model_name
        self.dim = dim
        self._batch_size = batch_size
        self._model: Any = SentenceTransformer(model_name, device="cpu")
        actual = self._model.get_sentence_embedding_dimension()
        if actual != dim:
            raise ValueError(
                f"El modelo {model_name} produce {actual} dimensiones; el esquema espera {dim}. "
                "Crea una migración para la nueva dimensión y re-vectoriza con el ETL."
            )
        self._is_e5 = "e5" in model_name.lower()

    def _prefix(self, kind: str, text: str) -> str:
        return f"{kind}: {text}" if self._is_e5 else text

    def _encode(self, texts: list[str]) -> list[Vector]:
        arr = self._model.encode(
            texts,
            batch_size=self._batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return [np.asarray(v, dtype=np.float32) for v in arr]

    def embed_documents(self, texts: Sequence[str]) -> list[Vector]:
        return self._encode([self._prefix("passage", t) for t in texts])

    def embed_query(self, text: str) -> Vector:
        return self._encode([self._prefix("query", text)])[0]


class HashingEmbedder:
    _TOKEN = re.compile(r"[a-z0-9ñ]+")

    def __init__(self, dim: int = 384, ngram_range: tuple[int, int] = (3, 5)) -> None:
        self.dim = dim
        self.model_name = f"hashing-{dim}"
        self._ngrams = ngram_range

    def _features(self, text: str) -> list[str]:
        folded = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
        words = self._TOKEN.findall(folded)
        feats = [f"w:{w}" for w in words]
        lo, hi = self._ngrams
        for w in words:
            padded = f"<{w}>"
            for n in range(lo, hi + 1):
                feats.extend(f"c:{padded[i : i + n]}" for i in range(max(1, len(padded) - n + 1)))
        return feats

    def _embed(self, text: str) -> Vector:
        vec = np.zeros(self.dim, dtype=np.float32)
        for feat in self._features(text):
            h = int.from_bytes(hashlib.blake2b(feat.encode(), digest_size=8).digest(), "little")
            vec[h % self.dim] += 1.0 if (h >> 63) & 1 else -1.0
        return normalize(vec)

    def embed_documents(self, texts: Sequence[str]) -> list[Vector]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> Vector:
        return self._embed(text)


@lru_cache
def _create(provider: str, model: str, dim: int) -> Embedder:
    if provider == "hashing":
        return HashingEmbedder(dim)
    return SentenceTransformerEmbedder(model, dim)


def get_embedder(settings: Settings) -> Embedder:
    """Instancia única por configuración (el modelo se carga una sola vez por proceso)."""
    return _create(settings.embedding_provider, settings.embedding_model, settings.embedding_dim)
