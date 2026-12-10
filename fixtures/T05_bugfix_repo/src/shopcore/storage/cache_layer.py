"""Namespaced TTL key-value cache layer."""

import time
from typing import Any, Optional


class CacheLayer:
    def __init__(self, namespace: str = "shopcore_v1", default_ttl: float = 300.0) -> None:
        self.namespace = namespace
        self.default_ttl = default_ttl
        self._store: dict[str, tuple[float, Any]] = {}
        self.hits: int = 0
        self.misses: int = 0

    def _qualify(self, key: str) -> str:
        return f"{self.namespace}:{key}"

    def get(self, key: str) -> Optional[Any]:
        full_key = self._qualify(key)
        entry = self._store.get(full_key)
        if entry is None:
            self.misses += 1
            return None
        expires_at, value = entry
        if time.monotonic() > expires_at:
            self._store.pop(full_key, None)
            self.misses += 1
            return None
        self.hits += 1
        return value

    def set(self, key: str, value: Any, ttl: Optional[float] = None) -> None:
        ttl_val = self.default_ttl if ttl is None else ttl
        full_key = self._qualify(key)
        self._store[full_key] = (time.monotonic() + ttl_val, value)

    def delete(self, key: str) -> bool:
        full_key = self._qualify(key)
        return self._store.pop(full_key, None) is not None

    def delete_prefix(self, prefix: str) -> int:
        # Remove all keys matching prefix within the cache store
        matching = [k for k in list(self._store.keys()) if k.startswith(prefix)]
        for k in matching:
            self._store.pop(k, None)
        return len(matching)

    def clear(self) -> None:
        self._store.clear()

    def stats(self) -> dict[str, int]:
        return {"size": len(self._store), "hits": self.hits, "misses": self.misses}
