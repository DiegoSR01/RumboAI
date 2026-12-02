"""Rate limiting por IP para endpoints de IA (RNF-03), ventana deslizante en memoria.

Suficiente para una réplica (HF Spaces / Render free). Para escalar horizontalmente,
sustituir ``SlidingWindowLimiter`` por una implementación sobre Redis con la misma interfaz.
"""

from __future__ import annotations

import math
import time
from collections import deque
from threading import Lock


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_s: float = 60.0, max_keys: int = 50_000) -> None:
        self.limit = limit
        self.window_s = window_s
        self._max_keys = max_keys
        self._hits: dict[str, deque[float]] = {}
        self._lock = Lock()

    def check(self, key: str, now: float | None = None) -> int:
        """Registra un intento. Devuelve 0 si se permite o los segundos a esperar si no."""
        now = time.monotonic() if now is None else now
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and now - hits[0] >= self.window_s:
                hits.popleft()
            if len(hits) >= self.limit:
                return max(1, math.ceil(self.window_s - (now - hits[0])))
            hits.append(now)
            if len(self._hits) > self._max_keys:
                self._evict(now)
            return 0

    def _evict(self, now: float) -> None:
        stale = [k for k, h in self._hits.items() if not h or now - h[-1] >= self.window_s]
        for k in stale:
            del self._hits[k]
