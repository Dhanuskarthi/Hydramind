"""Bounded in-memory TTL-LRU cache to prevent unbounded RAM growth."""

from __future__ import annotations

import time
from collections import OrderedDict
from typing import Any, Optional


class BoundedTTLCache:
    """Thread-safe-enough single-process LRU cache with per-entry TTL expiration."""

    def __init__(self, max_entries: int = 16, ttl_seconds: int = 900):
        self.max_entries = max(1, max_entries)
        self.ttl_seconds = max(1, ttl_seconds)
        self._store: OrderedDict[str, tuple[float, Any]] = OrderedDict()

    def get(self, key: str) -> Optional[Any]:
        item = self._store.get(key)
        if item is None:
            return None
        ts, value = item
        if (time.monotonic() - ts) >= self.ttl_seconds:
            self._store.pop(key, None)
            return None
        self._store.move_to_end(key)
        return value

    def set(self, key: str, value: Any) -> None:
        if key in self._store:
            self._store.move_to_end(key)
        self._store[key] = (time.monotonic(), value)
        while len(self._store) > self.max_entries:
            self._store.popitem(last=False)

    def clear(self) -> None:
        self._store.clear()

    def __len__(self) -> int:
        return len(self._store)
