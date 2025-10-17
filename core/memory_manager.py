# File: core/memory_manager.py
"""
Persistent key-value memory manager for FusionAI Phase 5.

Features:
- Simple JSON-backed persistent store
- Namespacing for different kinds of facts
- TTL support for ephemeral entries
- Thread-safe save/load
- Basic query / get / set / delete API
"""

from __future__ import annotations
import json
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional

DEFAULT_STORE_PATH = Path("data/memory_store.json")
_LOCK = threading.RLock()


class MemoryManager:
    def __init__(self, path: Path = DEFAULT_STORE_PATH):
        self.path = path
        self._store: Dict[str, Dict[str, Any]] = {}
        self._load()

    def _load(self):
        with _LOCK:
            if self.path.exists():
                try:
                    raw = json.loads(self.path.read_text(encoding="utf-8"))
                    self._store = raw or {}
                except Exception:
                    self._store = {}
            else:
                self._store = {}

    def _save(self):
        with _LOCK:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self._store, indent=2), encoding="utf-8")

    def _cleanup_expired(self):
        now = time.time()
        changed = False
        for namespace, items in list(self._store.items()):
            for key, payload in list(items.items()):
                exp = payload.get("_expires_at")
                if exp is not None and now >= exp:
                    del self._store[namespace][key]
                    changed = True
        if changed:
            self._save()

    def get(self, namespace: str, key: str, default: Any = None) -> Any:
        self._cleanup_expired()
        return self._store.get(namespace, {}).get(key, {}).get("value", default)

    def set(self, namespace: str, key: str, value: Any, ttl_seconds: Optional[int] = None):
        with _LOCK:
            if namespace not in self._store:
                self._store[namespace] = {}
            payload = {"value": value}
            if ttl_seconds is not None:
                payload["_expires_at"] = time.time() + ttl_seconds
            self._store[namespace][key] = payload
            self._save()

    def delete(self, namespace: str, key: str) -> bool:
        with _LOCK:
            ns = self._store.get(namespace)
            if not ns or key not in ns:
                return False
            del ns[key]
            if not ns:
                del self._store[namespace]
            self._save()
            return True

    def list_namespace(self, namespace: str) -> Dict[str, Any]:
        self._cleanup_expired()
        return {k: v.get("value") for k, v in self._store.get(namespace, {}).items()}

    def clear_namespace(self, namespace: str):
        with _LOCK:
            if namespace in self._store:
                del self._store[namespace]
                self._save()

    def dump(self) -> Dict[str, Any]:
        self._cleanup_expired()
        return {ns: {k: v.get("value") for k, v in items.items()} for ns, items in self._store.items()}


if __name__ == "__main__":
    # Basic smoke-test
    m = MemoryManager()
    m.set("prefs", "theme", "dark")
    m.set("ephemeral", "temp_token", "abc123", ttl_seconds=2)
    print("theme:", m.get("prefs", "theme"))
    print("temp:", m.get("ephemeral", "temp_token"))
    import time as _t

    _t.sleep(3)
    print("temp after expiry:", m.get("ephemeral", "temp_token", "expired"))
    print("Dump:", m.dump())
