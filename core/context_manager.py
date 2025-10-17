# File: core/context_manager.py
"""
ContextManager v3: merges short-term multi-turn context with long-term MemoryManager.

- Short-term context (in-memory) with time-based expiry
- On context fetch, optionally recall related long-term facts from MemoryManager
- Support manual reset/forget
"""

from __future__ import annotations
import time
import threading
from typing import Any, Dict, Optional

from core.memory_manager import MemoryManager

DEFAULT_SHORT_TERM_TTL = 3 * 60  # 3 minutes


class ContextManager:
    def __init__(self, memory_manager: MemoryManager, short_term_ttl: int = DEFAULT_SHORT_TERM_TTL):
        self.memory = memory_manager
        self.short_term_ttl = short_term_ttl
        self._ctx: Dict[str, Dict] = {}  # {key: {"value":..., "ts":...}}
        self._lock = threading.RLock()

    def set(self, key: str, value: Any):
        with self._lock:
            self._ctx[key] = {"value": value, "ts": time.time()}

    def get(self, key: str, recall_long_term: bool = True, default: Any = None):
        with self._lock:
            entry = self._ctx.get(key)
            if entry:
                if time.time() - entry["ts"] <= self.short_term_ttl:
                    return entry["value"]
                else:
                    # expired
                    del self._ctx[key]

        if recall_long_term:
            # try to recall from memory store (namespace 'facts' and 'prefs' common)
            val = self.memory.get("facts", key)
            if val is not None:
                return val
            val = self.memory.get("prefs", key)
            if val is not None:
                return val
        return default

    def clear_short_term(self):
        with self._lock:
            self._ctx = {}

    def forget_key(self, key: str):
        with self._lock:
            if key in self._ctx:
                del self._ctx[key]
        # also delete from long-term stores
        self.memory.delete("facts", key)
        self.memory.delete("prefs", key)

    def snapshot(self):
        # return combined view (short-term + long-term)
        with self._lock:
            self._cleanup_expired_locked()
            short = {k: v["value"] for k, v in self._ctx.items()}
        long_term = self.memory.dump()
        return {"short_term": short, "long_term": long_term}

    def _cleanup_expired_locked(self):
        now = time.time()
        keys = list(self._ctx.keys())
        for k in keys:
            if now - self._ctx[k]["ts"] > self.short_term_ttl:
                del self._ctx[k]


if __name__ == "__main__":
    mem = MemoryManager()
    cm = ContextManager(mem)
    cm.set("device", {"name": "living_room_light", "state": "on"})
    print("device:", cm.get("device"))
    mem.set("prefs", "theme", "dark")
    print("theme from long-term via get:", cm.get("theme"))
    print("snapshot:", cm.snapshot())
