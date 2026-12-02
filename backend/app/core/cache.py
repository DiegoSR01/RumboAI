"""Caché LRU con expiración en memoria (primer nivel antes de la caché en base de datos)."""

from __future__ import annotations

import time
from collections import OrderedDict
from typing import Generic, TypeVar

V = TypeVar("V")


class TTLCache(Generic[V]):
    def __init__(self, max_items: int, ttl_s: float) -> None:
        self._max = max_items
        self._ttl = ttl_s
        self._data: OrderedDict[str, tuple[float, V]] = OrderedDict()

    def get(self, key: str, now: float | None = None) -> V | None:
        now = time.monotonic() if now is None else now
        item = self._data.get(key)
        if item is None:
            return None
        expires, value = item
        if expires <= now:
            del self._data[key]
            return None
        self._data.move_to_end(key)
        return value

    def set(self, key: str, value: V, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        self._data[key] = (now + self._ttl, value)
        self._data.move_to_end(key)
        while len(self._data) > self._max:
            self._data.popitem(last=False)

    def __len__(self) -> int:
        return len(self._data)
