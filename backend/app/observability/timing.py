"""Medición de latencia por etapa (embedding, candidatos, ranking, explicaciones)."""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager


class Timings:
    def __init__(self) -> None:
        self._ms: dict[str, float] = {}
        self._start = time.perf_counter()

    @contextmanager
    def track(self, stage: str) -> Iterator[None]:
        t0 = time.perf_counter()
        try:
            yield
        finally:
            self._ms[stage] = self._ms.get(stage, 0.0) + (time.perf_counter() - t0) * 1000

    def as_dict(self) -> dict[str, float]:
        total = (time.perf_counter() - self._start) * 1000
        return {**{k: round(v, 2) for k, v in self._ms.items()}, "total": round(total, 2)}
